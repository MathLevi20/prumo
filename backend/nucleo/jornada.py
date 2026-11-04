"""
Motor da jornada do empreendimento (cap. 6).

Princípios: paralelismo, dependências (sem ciclos), documentos esperados,
evidência obrigatória para concluir e reabertura com motivo.
"""
from collections import defaultdict

from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import (
    ORDEM_FASES,
    SITUACOES_DOCUMENTO_VALIDAS,
    Condicao,
    Empreendimento,
    EtapaEmpreendimento,
    Fase,
    RequisitoDocumental,
    SituacaoDocumento,
    VersaoDocumento,
    VinculoDocumento,
)

Situacao = EtapaEmpreendimento.Situacao

CONDICOES = {
    Condicao.SEMPRE: lambda e: True,
    Condicao.SE_SPE: lambda e: e.possui_spe,
    Condicao.SE_TERRENO_TERCEIRO: lambda e: not e.terreno_proprio,
    Condicao.SE_FINANCIAMENTO: lambda e: e.financiamento_caixa,
    Condicao.SE_REGULARIZAR: lambda e: e.terreno_a_regularizar,
    Condicao.SE_AFETACAO: lambda e: e.patrimonio_afetacao,
}


@transaction.atomic
def aplicar_modelo(empreendimento: Empreendimento) -> int:
    """Copia o modelo vigente para o empreendimento. Mudanças futuras no modelo não o afetam."""
    etapas_modelo = list(
        empreendimento.modelo_jornada.etapas.prefetch_related("depende_de", "documentos_esperados")
    )
    copias: dict[int, EtapaEmpreendimento] = {}
    for modelo in etapas_modelo:
        aplica = CONDICOES[modelo.condicao](empreendimento)
        etapa = EtapaEmpreendimento.objects.create(
            empreendimento=empreendimento,
            etapa_modelo=modelo,
            codigo=modelo.codigo,
            nome=modelo.nome,
            fase=modelo.fase,
            ordem=modelo.ordem,
            quem_age=modelo.quem_age,
            classificacao=modelo.classificacao,
            fonte=modelo.fonte,
            situacao=Situacao.NAO_INICIADA if aplica else Situacao.NAO_SE_APLICA,
            justificativa=""
            if aplica
            else f"Condição “{Condicao(modelo.condicao).label}” não atendida pelas características do empreendimento.",
        )
        copias[modelo.id] = etapa
        RequisitoDocumental.objects.bulk_create(
            [RequisitoDocumental(etapa=etapa, tipo_documento=tipo) for tipo in modelo.documentos_esperados.all()]
        )
    for modelo in etapas_modelo:
        copias[modelo.id].depende_de.set([copias[d.id] for d in modelo.depende_de.all()])
    return len(copias)


# ---------------------------------------------------------------------------
# Documentos que atendem os requisitos
# ---------------------------------------------------------------------------
def situacao_atual(versao: VersaoDocumento) -> str | None:
    ultima = versao.situacoes.order_by("-registrado_em", "-id").first()
    return ultima.situacao if ultima else None


def tipos_atendidos(empreendimento: Empreendimento) -> set[int]:
    """Tipos de documento com versão atual conferida, protocolada ou aprovada no empreendimento."""
    vinculos = VinculoDocumento.objects.filter(empreendimento=empreendimento).select_related("documento").prefetch_related(
        Prefetch(
            "documento__versoes",
            queryset=VersaoDocumento.objects.order_by("-numero").prefetch_related(
                Prefetch("situacoes", queryset=SituacaoDocumento.objects.order_by("-registrado_em", "-id"))
            ),
        )
    )
    atendidos = set()
    for vinculo in vinculos:
        versoes = list(vinculo.documento.versoes.all())
        if not versoes:
            continue
        situacoes = list(versoes[0].situacoes.all())
        if situacoes and situacoes[0].situacao in SITUACOES_DOCUMENTO_VALIDAS:
            atendidos.add(vinculo.documento.tipo_id)
    return atendidos


def requisitos_pendentes(etapa: EtapaEmpreendimento, atendidos: set[int] | None = None) -> list[RequisitoDocumental]:
    if atendidos is None:
        atendidos = tipos_atendidos(etapa.empreendimento)
    return [
        r
        for r in etapa.requisitos.select_related("tipo_documento")
        if not r.nao_se_aplica and r.tipo_documento_id not in atendidos
    ]


def bloqueios_conclusao(etapa: EtapaEmpreendimento) -> list[str]:
    problemas = []
    for dep in etapa.depende_de.all():
        if not dep.resolvida:
            problemas.append(f"Depende de “{dep.codigo} · {dep.nome}” ({dep.get_situacao_display().lower()}).")
    for req in requisitos_pendentes(etapa):
        problemas.append(f"Documento esperado sem conferência: {req.tipo_documento.nome}.")
    return problemas


# ---------------------------------------------------------------------------
# Mudanças de situação
# ---------------------------------------------------------------------------
@transaction.atomic
def alterar_situacao(etapa: EtapaEmpreendimento, nova: str, usuario, *, evidencia="", motivo="") -> list[str]:
    """Aplica a mudança de situação respeitando as regras. Retorna códigos das etapas marcadas para revisão."""
    if nova not in Situacao.values:
        raise ValidationError({"situacao": "Situação inválida."})
    atual = etapa.situacao
    if nova == atual:
        raise ValidationError({"situacao": "A etapa já está nessa situação."})

    marcadas: list[str] = []

    if nova == Situacao.CONCLUIDA:
        problemas = bloqueios_conclusao(etapa)
        if problemas:
            raise ValidationError({"situacao": problemas})
        if not evidencia.strip():
            raise ValidationError({"evidencia": "Concluir exige registrar a evidência (ato, documento, protocolo ou decisão)."})
        etapa.evidencia_conclusao = evidencia.strip()
        etapa.concluida_em = timezone.now()
        etapa.concluida_por = usuario
        etapa.revisar = False
        etapa.motivo_revisao = ""
    elif nova == Situacao.NAO_SE_APLICA:
        if not usuario.interno:
            raise ValidationError({"situacao": "Somente a equipe interna marca etapas como “não se aplica”."})
        if not motivo.strip():
            raise ValidationError({"motivo": "Informe a justificativa para “não se aplica”."})
        etapa.justificativa = motivo.strip()
    else:
        if atual in (Situacao.CONCLUIDA, Situacao.NAO_SE_APLICA):
            # Reabertura: exige motivo e marca dependentes para revisão
            if not motivo.strip():
                raise ValidationError({"motivo": "Reabrir uma etapa exige informar o motivo."})
            for dependente in etapa.dependentes.filter(situacao=Situacao.CONCLUIDA):
                dependente.revisar = True
                dependente.motivo_revisao = f"Etapa {etapa.codigo} reaberta: {motivo.strip()}"
                dependente.save(update_fields=["revisar", "motivo_revisao", "atualizado_em"])
                marcadas.append(dependente.codigo)
            etapa.concluida_em = None
            etapa.concluida_por = None
            if atual == Situacao.NAO_SE_APLICA:
                etapa.justificativa = ""
            etapa.motivo_revisao = f"Reaberta: {motivo.strip()}"

    etapa.situacao = nova
    etapa.save()
    return marcadas


def depende_transitivamente(origem: EtapaEmpreendimento, alvo_id: int) -> bool:
    """Verdadeiro se `origem` depende (direta ou indiretamente) de `alvo_id`."""
    visitadas, pilha = set(), [origem]
    while pilha:
        atual = pilha.pop()
        if atual.id == alvo_id:
            return True
        if atual.id in visitadas:
            continue
        visitadas.add(atual.id)
        pilha.extend(atual.depende_de.all())
    return False


def definir_dependencias(etapa: EtapaEmpreendimento, novas: list[EtapaEmpreendimento]) -> None:
    for dep in novas:
        if dep.empreendimento_id != etapa.empreendimento_id:
            raise ValidationError({"depende_de": "Dependências devem ser do mesmo empreendimento."})
        if dep.id == etapa.id or depende_transitivamente(dep, etapa.id):
            raise ValidationError({"depende_de": f"Ciclo de dependência recusado: {dep.codigo} já depende de {etapa.codigo}."})
    etapa.depende_de.set(novas)


# ---------------------------------------------------------------------------
# Leitura consolidada
# ---------------------------------------------------------------------------
def progresso(etapas: list[EtapaEmpreendimento]) -> dict:
    aplicaveis = [e for e in etapas if e.situacao != Situacao.NAO_SE_APLICA]
    concluidas = [e for e in aplicaveis if e.situacao == Situacao.CONCLUIDA]
    total = len(aplicaveis)
    return {
        "aplicaveis": total,
        "concluidas": len(concluidas),
        "percentual": round(100 * len(concluidas) / total) if total else 0,
    }


def fase_atual(etapas: list[EtapaEmpreendimento]) -> str | None:
    """Primeira fase (na ordem da jornada) com etapas ainda não resolvidas."""
    abertas = sorted({e.fase for e in etapas if not e.resolvida}, key=lambda f: ORDEM_FASES[f])
    return abertas[0] if abertas else None


def fases_resumo(etapas: list[EtapaEmpreendimento]) -> list[dict]:
    por_fase = defaultdict(list)
    for e in etapas:
        por_fase[e.fase].append(e)
    resumo = []
    for fase in Fase:
        lista = por_fase.get(fase.value, [])
        if not lista:
            continue
        aplicaveis = [e for e in lista if e.situacao != Situacao.NAO_SE_APLICA]
        concluidas = sum(1 for e in aplicaveis if e.situacao == Situacao.CONCLUIDA)
        if not aplicaveis:
            estado = "nao_se_aplica"
        elif concluidas == len(aplicaveis):
            estado = "concluida"
        elif any(e.situacao == Situacao.EM_EXIGENCIA for e in lista):
            estado = "em_exigencia"
        elif any(e.situacao != Situacao.NAO_INICIADA for e in aplicaveis):
            estado = "em_andamento"
        else:
            estado = "nao_iniciada"
        resumo.append(
            {
                "fase": fase.value,
                "nome": fase.label,
                "total": len(lista),
                "aplicaveis": len(aplicaveis),
                "concluidas": concluidas,
                "estado": estado,
            }
        )
    return resumo


def etapas_disponiveis(etapas: list[EtapaEmpreendimento]) -> list[EtapaEmpreendimento]:
    """Etapas não iniciadas cujas dependências já estão resolvidas (podem começar agora)."""
    return [
        e
        for e in etapas
        if e.situacao == Situacao.NAO_INICIADA and all(d.resolvida for d in e.depende_de.all())
    ]
