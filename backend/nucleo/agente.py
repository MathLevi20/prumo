"""
Agente Prumo — verificação contínua do processo, validação documental,
notificações e conversa assistida.

O agente é determinístico e auditável: cada achado nasce de uma regra explícita
(prazo, validade, situação do documento, exigência do órgão ou requisito da
jornada). Ele não substitui a análise de nenhum órgão e não inventa dados.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from datetime import date, timedelta

from django.db.models import Prefetch
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from . import conformidade, jornada
from .acesso import empreendimentos_visiveis, obter_empreendimento
from .models import (
    Documento,
    Empreendimento,
    Empresa,
    EtapaEmpreendimento,
    Exigencia,
    Fase,
    MensagemAgente,
    NotificacaoAgente,
    Pendencia,
    Protocolo,
    SITUACOES_DOCUMENTO_VALIDAS,
    SituacaoDocumento,
    VersaoDocumento,
    VinculoDocumento,
)

# ---------------------------------------------------------------------------
# Vocabulário do agente
# ---------------------------------------------------------------------------
GRAVIDADE_PESO = {"critica": 4, "alta": 3, "media": 2, "baixa": 1}
GRAVIDADE_ORDEM = {"critica": 0, "alta": 1, "media": 2, "baixa": 3}
STATUS_LABEL = {
    "critico": "Crítico",
    "atencao": "Atenção",
    "em_dia": "Em dia",
    "concluido": "Concluído",
}
QUADRANTES = [
    {"chave": "agir", "titulo": "Agir agora", "descricao": "Alto impacto · alta urgência", "tom": "risk"},
    {"chave": "planejar", "titulo": "Planejar", "descricao": "Alto impacto · menor urgência", "tom": "warn"},
    {"chave": "resolver", "titulo": "Resolver rápido", "descricao": "Baixo impacto · alta urgência", "tom": "info"},
    {"chave": "monitorar", "titulo": "Monitorar", "descricao": "Baixo impacto · menor urgência", "tom": "ok"},
]

SUGESTOES = [
    "Como está a carteira?",
    "O que está atrasado?",
    "Valide os documentos",
    "Mostre o quadrante",
    "Qual a próxima providência?",
    "Dossiê de habilitação CAIXA",
]


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def _norm(texto: str) -> str:
    texto = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def _iso(valor):
    if valor is None:
        return None
    if isinstance(valor, (date,)):
        return valor.isoformat()
    return valor.isoformat() if hasattr(valor, "isoformat") else str(valor)


def _link(emp_id: int, aba: str = "resumo", **params) -> str:
    sufixo = ""
    if params:
        sufixo = "?" + "&".join(f"{k}={v}" for k, v in params.items())
    return f"/empreendimentos/{emp_id}/{aba}{sufixo}"


def _achado(
    emp: Empreendimento,
    tipo: str,
    gravidade: str,
    titulo: str,
    detalhe: str,
    aba: str,
    chave: str,
    *,
    ref: int | None = None,
) -> dict:
    return {
        "tipo": tipo,
        "gravidade": gravidade,
        "titulo": titulo,
        "detalhe": detalhe,
        "link": _link(emp.id, aba),
        "chave": f"emp:{emp.id}:{chave}",
        "empreendimento_id": emp.id,
        "empreendimento_nome": emp.nome,
        "ref": ref,
    }


# ---------------------------------------------------------------------------
# Leitura de documentos
# ---------------------------------------------------------------------------
def _documentos(emp: Empreendimento) -> list[dict]:
    vinculos = (
        emp.vinculos_documento.select_related("documento__tipo", "etapa")
        .prefetch_related(
            Prefetch(
                "documento__versoes",
                queryset=VersaoDocumento.objects.order_by("-numero").prefetch_related(
                    Prefetch(
                        "situacoes",
                        queryset=SituacaoDocumento.objects.order_by("-registrado_em", "-id"),
                    )
                ),
            )
        )
    )
    vistos: dict[int, dict] = {}
    for vinculo in vinculos:
        doc = vinculo.documento
        if doc.id in vistos:
            continue
        versoes = list(doc.versoes.all())
        ultima = versoes[0] if versoes else None
        situacoes = list(ultima.situacoes.all()) if ultima else []
        situacao = situacoes[0].situacao if situacoes else None
        vistos[doc.id] = {
            "id": doc.id,
            "titulo": doc.titulo or doc.tipo.nome,
            "tipo_id": doc.tipo_id,
            "tipo": doc.tipo.nome,
            "etapa": vinculo.etapa.codigo if vinculo.etapa_id else None,
            "versao": ultima.numero if ultima else None,
            "validade": ultima.validade if ultima else None,
            "situacao": situacao,
            "atendido": situacao in SITUACOES_DOCUMENTO_VALIDAS,
            "devolvido": situacao == SituacaoDocumento.Situacao.DEVOLVIDO,
            "em_exigencia": situacao == SituacaoDocumento.Situacao.EM_EXIGENCIA,
        }
    return list(vistos.values())


def _etapas_foco(etapas: list[EtapaEmpreendimento], fase_atual: str | None) -> list[EtapaEmpreendimento]:
    """Etapas em andamento/exigência e etapas disponíveis da fase atual."""
    foco = []
    for etapa in etapas:
        if etapa.situacao in (
            EtapaEmpreendimento.Situacao.EM_ANDAMENTO,
            EtapaEmpreendimento.Situacao.EM_EXIGENCIA,
        ):
            foco.append(etapa)
        elif (
            etapa.situacao == EtapaEmpreendimento.Situacao.NAO_INICIADA
            and etapa.fase == fase_atual
            and all(dep.resolvida for dep in etapa.depende_de.all())
        ):
            foco.append(etapa)
    return foco


# ---------------------------------------------------------------------------
# Diagnóstico de um processo
# ---------------------------------------------------------------------------
def diagnosticar(emp: Empreendimento, hoje: date | None = None, incluir_edital: bool = False) -> dict:
    hoje = hoje or timezone.localdate()
    etapas = list(
        emp.etapas.prefetch_related("depende_de", "requisitos__tipo_documento")
    )
    progresso = jornada.progresso(etapas)
    fase_atual = jornada.fase_atual(etapas)
    fase_nome = Fase(fase_atual).label if fase_atual else "Concluído"

    abertas = list(
        emp.pendencias.filter(situacao__in=Pendencia.ABERTAS).select_related(
            "responsavel_usuario", "responsavel_pessoa", "responsavel_orgao"
        )
    )
    impeditivas = sum(1 for p in abertas if p.impeditiva)
    atrasadas = sum(1 for p in abertas if p.atrasada)
    sem_responsavel = sum(1 for p in abertas if p.responsavel_chave == "sem")

    protocolos = list(emp.protocolos.select_related("orgao"))
    protocolos_abertos = sum(
        1 for p in protocolos if p.situacao in (Protocolo.Situacao.EM_ANALISE, Protocolo.Situacao.EM_EXIGENCIA)
    )
    exigencias = list(
        Exigencia.objects.filter(
            protocolo__empreendimento=emp,
            situacao__in=(Exigencia.Situacao.ABERTA, Exigencia.Situacao.NAO_ATENDIDA),
        ).select_related("protocolo__orgao")
    )

    docs = _documentos(emp)
    tipos_com_documento = {d["tipo_id"] for d in docs}
    atendidos = {d["tipo_id"] for d in docs if d["atendido"]}
    documentos_vencidos = sum(1 for d in docs if d["validade"] and d["validade"] < hoje)
    documentos_a_vencer = sum(
        1 for d in docs if d["validade"] and hoje <= d["validade"] <= hoje + timedelta(days=30)
    )
    documentos_devolvidos = sum(1 for d in docs if d["devolvido"])
    documentos_em_exigencia = sum(1 for d in docs if d["em_exigencia"])

    foco = _etapas_foco(etapas, fase_atual)
    faltando: dict[int, dict] = {}
    for etapa in foco:
        for req in etapa.requisitos.all():
            if req.nao_se_aplica or req.tipo_documento_id in atendidos or req.tipo_documento_id in tipos_com_documento:
                continue
            item = faltando.setdefault(
                req.tipo_documento_id,
                {"tipo": req.tipo_documento, "etapas": [], "gravidade": "media"},
            )
            if etapa.codigo not in item["etapas"]:
                item["etapas"].append(etapa.codigo)
            if etapa.situacao in (
                EtapaEmpreendimento.Situacao.EM_ANDAMENTO,
                EtapaEmpreendimento.Situacao.EM_EXIGENCIA,
            ):
                item["gravidade"] = "alta"

    achados: list[dict] = []

    # Documentos vencidos, a vencer, devolvidos e sem versão
    for d in docs:
        nome = d["titulo"]
        if d["versao"] is None:
            achados.append(
                _achado(emp, "documento", "media", f"Documento sem versão enviada: {nome}",
                        "O cadastro existe, mas nenhum arquivo foi anexado.", "documentos", f"doc:{d['id']}:sem-versao", ref=d["id"])
            )
        if d["devolvido"]:
            achados.append(
                _achado(emp, "documento", "alta", f"Documento devolvido para correção: {nome}",
                        "A última conferência devolveu o documento; é preciso enviar nova versão.",
                        "documentos", f"doc:{d['id']}:devolvido", ref=d["id"])
            )
        elif d["em_exigencia"]:
            achados.append(
                _achado(emp, "documento", "alta", f"Documento em exigência: {nome}",
                        "O órgão apontou exigência sobre este documento.", "documentos",
                        f"doc:{d['id']}:em-exigencia", ref=d["id"])
            )
        if d["validade"]:
            if d["validade"] < hoje:
                achados.append(
                    _achado(emp, "documento", "alta", f"Documento vencido: {nome}",
                            f"Validade em {d['validade']:%d/%m/%Y} (versão {d['versao']}).", "documentos",
                            f"doc:{d['id']}:vencido", ref=d["id"])
                )
            elif d["validade"] <= hoje + timedelta(days=30):
                achados.append(
                    _achado(emp, "documento", "media", f"Documento vence em {(d['validade'] - hoje).days} dia(s): {nome}",
                            f"Validade em {d['validade']:%d/%m/%Y}.", "documentos",
                            f"doc:{d['id']}:vencendo", ref=d["id"])
                )

    # Requisitos documentais das etapas em foco
    for tipo_id, item in faltando.items():
        tipo = item["tipo"]
        etapas_txt = ", ".join(item["etapas"])
        achados.append(
            _achado(
                emp, "documento", item["gravidade"],
                f"Documento esperado ainda não localizado: {tipo.nome}",
                f"Requisito das etapas {etapas_txt}. Envie e confira o documento para liberar a conclusão.",
                "documentos", f"req:{tipo_id}", ref=tipo_id,
            )
        )

    # Pendências
    for p in abertas:
        if p.atrasada:
            dias = (hoje - p.prazo).days
            achados.append(
                _achado(
                    emp, "pendencia", "alta" if p.impeditiva else "media",
                    f"Pendência em atraso há {dias} dia(s): {p.titulo}",
                    p.proxima_providencia or "Atualize a próxima providência e o responsável.",
                    "pendencias", f"pend:{p.id}:atraso", ref=p.id,
                )
            )
        if p.responsavel_chave == "sem":
            achados.append(
                _achado(emp, "pendencia", "alta" if p.impeditiva else "media",
                        f"Pendência sem responsável: {p.titulo}",
                        "Defina quem age para que a cobrança não fique órfã.", "pendencias",
                        f"pend:{p.id}:sem-dono", ref=p.id)
            )

    # Exigências de órgão
    for x in exigencias:
        if not x.prazo_resposta:
            continue
        dias = (x.prazo_resposta - hoje).days
        if dias < 0:
            achados.append(
                _achado(emp, "exigencia", "alta", f"Exigência vencida de {x.protocolo.orgao}",
                        f"{x.descricao[:180]} · prazo {x.prazo_resposta:%d/%m/%Y}.", "protocolos",
                        f"exig:{x.id}:vencida", ref=x.protocolo_id)
            )
        elif dias <= 3:
            achados.append(
                _achado(emp, "exigencia", "media", f"Exigência de {x.protocolo.orgao} vence em {dias} dia(s)",
                        x.descricao[:180], "protocolos", f"exig:{x.id}:vence", ref=x.protocolo_id)
            )

    # Protocolos com previsão de resposta ultrapassada
    for pr in protocolos:
        if pr.situacao == Protocolo.Situacao.EM_ANALISE and pr.previsao_resposta and pr.previsao_resposta < hoje:
            achados.append(
                _achado(emp, "prazo", "media", f"Previsão de resposta de {pr.orgao} ultrapassada",
                        f"Protocolo nº {pr.numero}: cobrar posição do órgão.", "protocolos",
                        f"proto:{pr.id}:previsao", ref=pr.id)
            )

    # Etapas em exigência ou marcadas para revisão
    for etapa in etapas:
        if etapa.situacao == EtapaEmpreendimento.Situacao.EM_EXIGENCIA:
            achados.append(
                _achado(emp, "status", "alta", f"Etapa {etapa.codigo} em exigência: {etapa.nome}",
                        "Há uma exigência de órgão ou uma pendência impeditiva travando esta etapa.",
                        "jornada", f"etapa:{etapa.id}:exigencia", ref=etapa.id)
            )
        if etapa.revisar:
            achados.append(
                _achado(emp, "status", "media", f"Etapa {etapa.codigo} marcada para revisão",
                        etapa.motivo_revisao or "Uma dependência foi reaberta.", "jornada",
                        f"etapa:{etapa.id}:revisar", ref=etapa.id)
            )

    # Regras legais do rule-checking que não se repetem acima
    for alerta in conformidade.verificar(emp)["alertas"]:
        if alerta["regra"] in ("R10", "R11", "R13"):
            achados.append(
                _achado(emp, "status", alerta["severidade"], alerta["titulo"], alerta["detalhe"],
                        alerta["aba"], f"regra:{alerta['regra']}:{alerta.get('ref') or ''}", ref=alerta.get("ref"))
            )

    # Cadastro
    if not emp.responsavel_interno_id:
        achados.append(
            _achado(emp, "status", "baixa", "Empreendimento sem responsável interno",
                    "Defina quem conduz o processo na consultoria.", "resumo", "cadastro:sem-responsavel")
        )
    if emp.latitude is None:
        achados.append(
            _achado(emp, "status", "baixa", "Localização não informada",
                    "Informe as coordenadas para o mapa da carteira.", "resumo", "cadastro:sem-local")
        )

    # Dossiê de habilitação do edital (opcional)
    if incluir_edital:
        edital = validar_edital(emp, hoje)
        for indice, item in enumerate(edital["itens"]):
            if item["situacao"] == "ok":
                continue
            gravidade = "alta" if item["situacao"] == "vencido" else "media"
            achados.append(
                _achado(emp, "edital", gravidade, f"Dossiê CAIXA — {item['requisito']}",
                        f"{item['detalhe']} Base: {item['base']}.", "resumo", f"edital:{indice}", ref=indice)
            )

    achados.sort(key=lambda a: (GRAVIDADE_ORDEM[a["gravidade"]], a["titulo"]))
    contagem = {g: sum(1 for a in achados if a["gravidade"] == g) for g in GRAVIDADE_PESO}

    # Próximo prazo relevante
    prazos: list[tuple[str, date]] = []
    for p in abertas:
        if p.prazo:
            prazos.append(("pendencia", p.prazo))
    for x in exigencias:
        if x.prazo_resposta:
            prazos.append(("exigencia", x.prazo_resposta))
    for pr in protocolos:
        if pr.previsao_resposta and pr.situacao == Protocolo.Situacao.EM_ANALISE:
            prazos.append(("protocolo", pr.previsao_resposta))
    for d in docs:
        if d["validade"]:
            prazos.append(("documento", d["validade"]))
    proximo = min(prazos, key=lambda item: item[1]) if prazos else None
    proximo_prazo = proximo[1] if proximo else None
    dias_prazo = (proximo_prazo - hoje).days if proximo_prazo else None

    # Impacto e urgência (0–100)
    exigencias_vencidas = sum(
        1 for x in exigencias if x.prazo_resposta and x.prazo_resposta < hoje
    )
    criticos = contagem["critica"]
    impacto = min(
        100,
        30 * impeditivas
        + 12 * atrasadas
        + 10 * exigencias_vencidas
        + 7 * documentos_vencidos
        + 5 * documentos_devolvidos
        + 4 * len(faltando)
        + 2 * sem_responsavel
        + 12 * criticos,
    )
    if any((valor - hoje).days < 0 for _, valor in prazos):
        urgencia = 100
    elif dias_prazo is None:
        urgencia = 10
    elif dias_prazo <= 0:
        urgencia = 95
    elif dias_prazo <= 3:
        urgencia = 85
    elif dias_prazo <= 7:
        urgencia = 70
    elif dias_prazo <= 15:
        urgencia = 50
    elif dias_prazo <= 30:
        urgencia = 30
    else:
        urgencia = 15
    if impeditivas:
        urgencia = max(urgencia, 60)
    risco = round(0.6 * impacto + 0.4 * urgencia)

    if progresso["percentual"] >= 100:
        status = "concluido"
    elif criticos or (impeditivas and atrasadas) or risco >= 75:
        status = "critico"
    elif contagem["alta"] or contagem["media"] or risco >= 35:
        status = "atencao"
    else:
        status = "em_dia"

    if impacto >= 50 and urgencia >= 50:
        quadrante = "agir"
    elif impacto >= 50:
        quadrante = "planejar"
    elif urgencia >= 50:
        quadrante = "resolver"
    else:
        quadrante = "monitorar"

    return {
        "id": emp.id,
        "nome": emp.nome,
        "empresa": str(emp.empresa),
        "empresa_id": emp.empresa_id,
        "municipio": emp.municipio,
        "uf": emp.uf,
        "fase": fase_atual,
        "fase_nome": fase_nome,
        "progresso": progresso,
        "status": status,
        "status_label": STATUS_LABEL[status],
        "risco": risco,
        "impacto": impacto,
        "urgencia": urgencia,
        "quadrante": quadrante,
        "pendencias_abertas": len(abertas),
        "impeditivas": impeditivas,
        "atrasadas": atrasadas,
        "sem_responsavel": sem_responsavel,
        "exigencias_abertas": len(exigencias),
        "protocolos_abertos": protocolos_abertos,
        "documentos_total": len(docs),
        "documentos_vencidos": documentos_vencidos,
        "documentos_a_vencer": documentos_a_vencer,
        "documentos_devolvidos": documentos_devolvidos,
        "documentos_em_exigencia": documentos_em_exigencia,
        "requisitos_faltando": len(faltando),
        "proximo_prazo": _iso(proximo_prazo),
        "dias_para_prazo": dias_prazo,
        "achados": achados,
        "contagem": contagem,
        "documentos": [
            {
                **d,
                "validade": _iso(d["validade"]),
                "vencido": bool(d["validade"] and d["validade"] < hoje),
            }
            for d in docs
        ],
    }


# ---------------------------------------------------------------------------
# Quadrante de prioridades
# ---------------------------------------------------------------------------
def montar_quadrante(processos: list[dict]) -> list[dict]:
    grupos = {q["chave"]: {**q, "itens": []} for q in QUADRANTES}
    for p in processos:
        grupos[p["quadrante"]]["itens"].append(p)
    for grupo in grupos.values():
        grupo["itens"].sort(key=lambda p: (-p["risco"], -p["urgencia"]))
        grupo["total"] = len(grupo["itens"])
    return list(grupos.values())


# ---------------------------------------------------------------------------
# Dossiê de habilitação do Edital CAIXA LC 0243/7081-2026
# ---------------------------------------------------------------------------
CHECKLIST_EDITAL = [
    {
        "grupo": "Habilitação jurídica",
        "requisito": "Ato constitutivo, estatuto ou contrato social registrado",
        "base": "Edital LC 0243/7081-2026, item 9.3.1.1",
        "termos": ("contrato social", "estatuto", "ato constitutivo"),
        "modelo_declaracao": None,
    },
    {
        "grupo": "Habilitação jurídica",
        "requisito": "Inscrição no CNPJ (ou CPF, para pessoa física)",
        "base": "Edital LC 0243/7081-2026, item 9.3.2 e Anexo II",
        "termos": ("cnpj", "cartão cnpj", "inscrição"),
        "modelo_declaracao": None,
    },
    {
        "grupo": "Regularidade fiscal",
        "requisito": "CND de tributos federais e dívida ativa da União",
        "base": "Edital LC 0243/7081-2026, item 9.3.2.1",
        "termos": ("tributos federais", "certidão negativa", "certidões de regularidade", "cnd"),
        "modelo_declaracao": None,
    },
    {
        "grupo": "Regularidade fiscal",
        "requisito": "Certificado de regularidade do FGTS",
        "base": "Edital LC 0243/7081-2026, item 9.3.2.2",
        "termos": ("fgts", "certidões de regularidade"),
        "modelo_declaracao": None,
    },
    {
        "grupo": "Qualificação econômico-financeira",
        "requisito": "Certidão negativa de falência ou recuperação judicial",
        "base": "Edital LC 0243/7081-2026, item 9.3.3.1",
        "termos": ("falência", "recuperação judicial", "insolvência"),
        "modelo_declaracao": None,
    },
    {
        "grupo": "Qualificação econômico-financeira",
        "requisito": "Balanço patrimonial, DRE ou ECF dos últimos exercícios",
        "base": "Edital LC 0243/7081-2026, item 9.3.3 e Anexo II",
        "termos": ("balanço", "dre", "ecf", "demonstra"),
        "modelo_declaracao": None,
    },
    {
        "grupo": "Declarações",
        "requisito": "Declaração do art. 7º, XXXIII, da Constituição (menor aprendiz)",
        "base": "Edital LC 0243/7081-2026, item 9.5",
        "termos": ("menor", "aprendiz", "declaração"),
        "modelo_declaracao": "menor_aprendiz",
    },
    {
        "grupo": "Integridade",
        "requisito": "Termo de compromisso de combate à corrupção e ao conluio (Anexo V)",
        "base": "Edital LC 0243/7081-2026, item 9.6",
        "termos": ("corrupção", "conluio", "termo de compromisso", "anticorrupção"),
        "modelo_declaracao": "integridade_anexo_v",
    },
]


def _empresas_do_processo(emp: Empreendimento) -> list:
    ids = {emp.empresa_id}
    for participacao in emp.participacoes.all():
        if participacao.empresa_id:
            ids.add(participacao.empresa_id)
    return list(Empresa.objects.filter(id__in=ids).order_by("razao_social"))


def _avaliar_versao(doc: Documento, hoje: date) -> tuple[str, VersaoDocumento | None, str]:
    versoes = list(doc.versoes.all())
    ultima = versoes[0] if versoes else None
    if not ultima:
        return "pendente", None, "Documento cadastrado, mas sem versão enviada."
    if ultima.validade and ultima.validade < hoje:
        return "vencido", ultima, f"Versão {ultima.numero} vencida em {ultima.validade:%d/%m/%Y}."
    detalhe = f"Versão {ultima.numero} localizada" + (
        f", válida até {ultima.validade:%d/%m/%Y}." if ultima.validade else "."
    )
    return "ok", ultima, detalhe


def validar_edital(emp: Empreendimento, hoje: date | None = None) -> dict:
    """Confere o dossiê de habilitação da empresa proponente contra o item 9 do edital."""
    hoje = hoje or timezone.localdate()
    empresas = _empresas_do_processo(emp)
    documentos = list(
        Documento.objects.filter(empresa__in=empresas)
        .select_related("tipo", "empresa")
        .prefetch_related(
            Prefetch(
                "versoes",
                queryset=VersaoDocumento.objects.order_by("-numero").prefetch_related(
                    Prefetch("situacoes", queryset=SituacaoDocumento.objects.order_by("-registrado_em", "-id"))
                ),
            )
        )
    )
    itens = []
    for regra in CHECKLIST_EDITAL:
        encontrados = [
            doc for doc in documentos
            if any(termo in _norm(f"{doc.tipo.nome} {doc.titulo or ''}") for termo in regra["termos"])
        ]
        if not encontrados:
            itens.append({
                **{k: regra[k] for k in ("grupo", "requisito", "base", "modelo_declaracao")},
                "situacao": "faltante",
                "documento": None,
                "documento_id": None,
                "versao_id": None,
                "sha256": None,
                "validade": None,
                "detalhe": "Nenhum documento deste tipo foi localizado no cadastro da empresa.",
            })
            continue
        # Se houver mais de um documento do mesmo tipo, prefere o que está válido.
        prioridade = {"ok": 0, "pendente": 1, "vencido": 2}
        avaliacoes = [(_avaliar_versao(doc, hoje), doc) for doc in encontrados]
        (situacao, ultima, detalhe), doc = min(avaliacoes, key=lambda item: prioridade[item[0][0]])
        itens.append({
            **{k: regra[k] for k in ("grupo", "requisito", "base", "modelo_declaracao")},
            "situacao": situacao,
            "documento": doc.titulo or doc.tipo.nome,
            "documento_id": doc.id,
            "versao_id": ultima.id if ultima else None,
            "sha256": ultima.sha256 if ultima else None,
            "validade": _iso(ultima.validade) if ultima else None,
            "detalhe": detalhe,
        })
    resumo = {
        "ok": sum(1 for i in itens if i["situacao"] == "ok"),
        "faltantes": sum(1 for i in itens if i["situacao"] == "faltante"),
        "vencidos": sum(1 for i in itens if i["situacao"] == "vencido"),
        "pendentes": sum(1 for i in itens if i["situacao"] == "pendente"),
    }
    return {
        "empreendimento": {"id": emp.id, "nome": emp.nome},
        "empresas": [{"id": e.id, "nome": e.razao_social} for e in empresas],
        "itens": itens,
        "resumo": resumo,
        "verificado_em": timezone.now().isoformat(),
    }


# ---------------------------------------------------------------------------
# Notificações
# ---------------------------------------------------------------------------
def _serializar_notificacao(n: NotificacaoAgente) -> dict:
    return {
        "id": n.id,
        "tipo": n.tipo,
        "tipo_label": n.get_tipo_display(),
        "gravidade": n.gravidade,
        "gravidade_label": n.get_gravidade_display(),
        "titulo": n.titulo,
        "detalhe": n.detalhe,
        "link": n.link,
        "empreendimento_id": n.empreendimento_id,
        "empreendimento_nome": n.empreendimento.nome if n.empreendimento_id else None,
        "lida": n.lida_em is not None,
        "criada_em": _iso(n.criada_em),
        "resolvida_em": _iso(n.resolvida_em),
    }


def listar_notificacoes(usuario, empreendimento_id: int | None = None) -> dict:
    qs = NotificacaoAgente.objects.filter(usuario=usuario, resolvida_em__isnull=True).select_related("empreendimento")
    if empreendimento_id:
        qs = qs.filter(empreendimento_id=empreendimento_id)
    itens = [_serializar_notificacao(n) for n in qs[:60]]
    # Mais graves primeiro; dentro da mesma gravidade, a ordem de criação é preservada.
    itens.sort(key=lambda n: GRAVIDADE_ORDEM[n["gravidade"]])
    por_gravidade = Counter(n["gravidade"] for n in itens)
    return {
        "total": len(itens),
        "nao_lidas": sum(1 for n in itens if not n["lida"]),
        "por_gravidade": {g: por_gravidade.get(g, 0) for g in GRAVIDADE_PESO},
        "itens": itens,
    }


def marcar_lida(usuario, notificacao_id: int) -> dict:
    try:
        notificacao = NotificacaoAgente.objects.get(pk=notificacao_id, usuario=usuario)
    except NotificacaoAgente.DoesNotExist:
        raise ValidationError({"notificacao": "Notificação não encontrada."})
    if not notificacao.lida_em:
        notificacao.lida_em = timezone.now()
        notificacao.save(update_fields=["lida_em", "atualizada_em"])
    return _serializar_notificacao(notificacao)


def marcar_todas_lidas(usuario) -> int:
    return NotificacaoAgente.objects.filter(
        usuario=usuario, resolvida_em__isnull=True, lida_em__isnull=True
    ).update(lida_em=timezone.now())


# ---------------------------------------------------------------------------
# Visão consolidada
# ---------------------------------------------------------------------------
def _processos(usuario, empreendimento_id: int | None = None) -> list[Empreendimento]:
    qs = empreendimentos_visiveis(usuario).select_related("empresa", "modalidade", "responsavel_interno")
    if empreendimento_id:
        emp = obter_empreendimento(usuario, empreendimento_id)
        qs = qs.filter(pk=emp.pk)
    return list(qs.order_by("nome"))


def visao(usuario, empreendimento_id: int | None = None, incluir_edital: bool = False) -> dict:
    hoje = timezone.localdate()
    processos = [diagnosticar(emp, hoje, incluir_edital=incluir_edital) for emp in _processos(usuario, empreendimento_id)]
    notificacoes = listar_notificacoes(usuario, empreendimento_id)
    documentos = sorted(
        [a for p in processos for a in p["achados"] if a["tipo"] == "documento"],
        key=lambda a: (GRAVIDADE_ORDEM[a["gravidade"]], a["titulo"]),
    )[:14]
    resumo = {
        "processos": len(processos),
        "criticos": sum(1 for p in processos if p["status"] == "critico"),
        "atencao": sum(1 for p in processos if p["status"] == "atencao"),
        "em_dia": sum(1 for p in processos if p["status"] in ("em_dia", "concluido")),
        "achados": sum(len(p["achados"]) for p in processos),
        "criticos_achados": sum(p["contagem"]["critica"] for p in processos),
        "altos": sum(p["contagem"]["alta"] for p in processos),
        "pendencias_atrasadas": sum(p["atrasadas"] for p in processos),
        "documentos_vencidos": sum(p["documentos_vencidos"] for p in processos),
        "documentos_a_vencer": sum(p["documentos_a_vencer"] for p in processos),
        "requisitos_faltando": sum(p["requisitos_faltando"] for p in processos),
        "notificacoes_nao_lidas": notificacoes["nao_lidas"],
    }
    ultima = NotificacaoAgente.objects.filter(usuario=usuario).order_by("-atualizada_em").values_list(
        "atualizada_em", flat=True
    ).first()
    return {
        "gerado_em": timezone.now().isoformat(),
        "resumo": resumo,
        "processos": processos,
        "quadrante": montar_quadrante(processos),
        "notificacoes": notificacoes,
        "documentos": documentos,
        "sugestoes": SUGESTOES,
        "ultima_verificacao": _iso(ultima),
    }


def verificar(usuario, empreendimento_id: int | None = None, incluir_edital: bool = False) -> dict:
    """Executa a verificação e persiste os achados como notificações do usuário."""
    dados = visao(usuario, empreendimento_id, incluir_edital=incluir_edital)
    agora = timezone.now()
    chaves: set[str] = set()
    criadas = 0
    for processo in dados["processos"]:
        for achado in processo["achados"]:
            if achado["gravidade"] == "baixa" and achado["tipo"] == "status":
                continue
            chaves.add(achado["chave"])
            _, nova = NotificacaoAgente.objects.update_or_create(
                usuario=usuario,
                chave=achado["chave"],
                defaults={
                    "empreendimento_id": achado["empreendimento_id"],
                    "tipo": achado["tipo"] if achado["tipo"] in NotificacaoAgente.Tipo.values else "status",
                    "gravidade": achado["gravidade"],
                    "titulo": achado["titulo"],
                    "detalhe": achado["detalhe"],
                    "link": achado["link"],
                    "resolvida_em": None,
                },
            )
            criadas += 1 if nova else 0
    # Achados que desapareceram deixam de ser notificações ativas. Quando a
    # verificação é de um único processo, não toca nas notificações dos demais.
    ativas = NotificacaoAgente.objects.filter(usuario=usuario, resolvida_em__isnull=True)
    if empreendimento_id:
        ativas = ativas.filter(empreendimento_id=empreendimento_id)
    ativas.exclude(chave__in=chaves).update(resolvida_em=agora)
    dados["notificacoes"] = listar_notificacoes(usuario, empreendimento_id)
    dados["resumo"]["notificacoes_nao_lidas"] = dados["notificacoes"]["nao_lidas"]
    dados["notificacoes_criadas"] = criadas
    dados["ultima_verificacao"] = agora.isoformat()
    return dados


# ---------------------------------------------------------------------------
# Conversa
# ---------------------------------------------------------------------------
def _processo_por_texto(processos: list[dict], texto: str) -> dict | None:
    alvo = _norm(texto)
    melhor, pontos = None, 0
    for processo in processos:
        base = _norm(f"{processo['nome']} {processo['empresa']}")
        score = sum(1 for token in re.findall(r"[a-z0-9]{4,}", base) if token in alvo)
        if score > pontos:
            melhor, pontos = processo, score
    return melhor if pontos else None


def _cartoes(achados: list[dict], limite: int = 4) -> list[dict]:
    return [
        {
            "tipo": a["tipo"],
            "gravidade": a["gravidade"],
            "titulo": a["titulo"],
            "detalhe": a["detalhe"],
            "link": a["link"],
        }
        for a in achados[:limite]
    ]


def _resumo_carteira(dados: dict) -> str:
    r = dados["resumo"]
    return (
        f"Monitoro {r['processos']} processo(s): {r['criticos']} em estado crítico, "
        f"{r['atencao']} em atenção e {r['em_dia']} em dia. "
        f"São {r['achados']} achado(s), {r['documentos_vencidos']} documento(s) vencido(s) "
        f"e {r['pendencias_atrasadas']} pendência(s) em atraso."
    )


def _responder(usuario, texto: str) -> tuple[str, dict]:
    dados = visao(usuario)
    alvo = _norm(texto)
    processo = _processo_por_texto(dados["processos"], texto)

    # 1. Dossiê de habilitação do edital
    if any(t in alvo for t in ("edital", "habilitacao", "habilitacao caixa", "dossie", "proponente")):
        emp = processo or (dados["processos"][0] if dados["processos"] else None)
        if not emp:
            return "Não encontrei processos visíveis para validar o dossiê.", {"tipo": "texto"}
        edital = validar_edital(_processos(usuario, emp["id"])[0])
        r = edital["resumo"]
        resposta = (
            f"Dossiê CAIXA de **{emp['nome']}**: {r['ok']} item(ns) ok, {r['faltantes']} faltante(s), "
            f"{r['vencidos']} vencido(s) e {r['pendentes']} pendente(s). "
            "O checklist segue o item 9 do Edital LC 0243/7081-2026."
        )
        return resposta, {
            "tipo": "edital",
            "edital": edital,
            "cartoes": [
                {
                    "tipo": "edital",
                    "gravidade": "alta" if item["situacao"] == "vencido" else "media",
                    "titulo": f"{item['requisito']} — {item['situacao']}",
                    "detalhe": item["detalhe"],
                    "link": _link(emp["id"], "resumo"),
                }
                for item in edital["itens"] if item["situacao"] != "ok"
            ][:5],
        }

    # 2. Quadrante
    if "quadrante" in alvo or "prioridade" in alvo:
        partes = [f"{q['titulo']}: {q['total']}" for q in dados["quadrante"]]
        return (
            "Prioridades por impacto × urgência — " + "; ".join(partes) + ". "
            "Os processos em **Agir agora** pedem decisão nesta semana.",
            {"tipo": "quadrante", "quadrante": dados["quadrante"]},
        )

    # 3. Documentos
    if any(t in alvo for t in ("documento", "documentos", "valide", "validar", "certidao", "certidoes")):
        achados = sorted(
            [a for p in dados["processos"] for a in p["achados"] if a["tipo"] == "documento"],
            key=lambda a: (GRAVIDADE_ORDEM[a["gravidade"]], a["titulo"]),
        )
        if not achados:
            return "Nenhum achado documental nos processos visíveis. Última validação sem pendências.", {"tipo": "documentos"}
        resposta = (
            f"Encontrei {len(achados)} achado(s) documental(is). "
            f"{sum(1 for a in achados if a['gravidade'] == 'alta')} de gravidade alta. "
            "Priorize vencidos e devolvidos para não travar protocolos."
        )
        return resposta, {"tipo": "documentos", "cartoes": _cartoes(achados, 6)}

    # 4. Pendências e atrasos
    if any(t in alvo for t in ("pendencia", "pendencias", "atras", "atraso", "trav")):
        achados = sorted(
            [a for p in dados["processos"] for a in p["achados"] if a["tipo"] in ("pendencia", "exigencia")],
            key=lambda a: (GRAVIDADE_ORDEM[a["gravidade"]], a["titulo"]),
        )
        if not achados:
            return "Nenhuma pendência ou exigência crítica nos processos visíveis.", {"tipo": "pendencias"}
        return (
            f"Há {len(achados)} pendência(s)/exigência(s) que merecem cobrança. "
            f"As mais graves estão abaixo.",
            {"tipo": "pendencias", "cartoes": _cartoes(achados, 6)},
        )

    # 5. Prazos
    if any(t in alvo for t in ("prazo", "prazos", "venc", "calendario")):
        com_prazo = sorted(
            [p for p in dados["processos"] if p["proximo_prazo"]],
            key=lambda p: p["proximo_prazo"],
        )
        if not com_prazo:
            return "Nenhum prazo registrado nos processos visíveis.", {"tipo": "prazos"}
        return (
            "Próximos prazos por processo: "
            + "; ".join(f"{p['nome']} — {p['proximo_prazo']}" for p in com_prazo[:5])
            + ".",
            {"tipo": "prazos", "cartoes": [
                {"tipo": "prazo", "gravidade": "alta" if p["dias_para_prazo"] is not None and p["dias_para_prazo"] < 0 else "media",
                 "titulo": f"{p['nome']} — {p['proximo_prazo']}",
                 "detalhe": f"{p['dias_para_prazo']} dia(s) · {p['fase_nome']}",
                 "link": _link(p["id"], "resumo")}
                for p in com_prazo[:5]
            ]},
        )

    # 6. Notificações
    if any(t in alvo for t in ("notificacao", "notificacoes", "aviso", "avisos")):
        n = dados["notificacoes"]
        return (
            f"Você tem {n['nao_lidas']} notificação(ões) não lida(s) de um total de {n['total']} ativa(s). "
            "As mais graves estão na lista de notificações desta página.",
            {"tipo": "notificacoes", "notificacoes": n},
        )

    # 7. Processo específico
    if processo:
        p = processo
        topo = p["achados"][0]["titulo"] if p["achados"] else "Nenhum achado pendente."
        resposta = (
            f"**{p['nome']}** está em {p['fase_nome']}, com {p['progresso']['percentual']}% concluído. "
            f"Status **{p['status_label']}** (risco {p['risco']}/100). "
            f"{p['pendencias_abertas']} pendência(s) aberta(s), {p['impeditivas']} impeditiva(s), "
            f"{p['documentos_vencidos']} documento(s) vencido(s) e {p['requisitos_faltando']} requisito(s) em falta. "
            f"Próxima providência: {topo}"
        )
        return resposta, {"tipo": "processo", "processo": p, "cartoes": _cartoes(p["achados"], 4)}

    # 8. Verificação explícita
    if any(t in alvo for t in ("verific", "status", "como esta", "carteira", "resumo", "geral")):
        dados = verificar(usuario)
        return (
            "Verifiquei agora os processos visíveis. " + _resumo_carteira(dados) +
            " As notificações foram atualizadas.",
            {"tipo": "verificacao", "resumo": dados["resumo"], "cartoes": _cartoes(
                [a for p in dados["processos"] for a in p["achados"]], 4
            )},
        )

    # 9. Ajuda
    if any(t in alvo for t in ("ajuda", "oi", "ola", "bom dia", "boa tarde", "boa noite", "o que voce faz")):
        return (
            "Eu verifico o status dos processos, valido documentos e prazos, gero notificações e "
            "organizo as prioridades no quadrante. Pergunte pelo nome de um empreendimento, "
            "peça “valide os documentos”, “o que está atrasado?” ou “dossiê CAIXA”.",
            {"tipo": "ajuda", "sugestoes": SUGESTOES},
        )

    # 10. Fallback
    topo = sorted(
        [a for p in dados["processos"] for a in p["achados"]],
        key=lambda a: (GRAVIDADE_ORDEM[a["gravidade"]], a["titulo"]),
    )
    return (
        _resumo_carteira(dados) + " Posso detalhar um processo, validar documentos, listar prazos ou abrir o dossiê CAIXA.",
        {"tipo": "resumo", "cartoes": _cartoes(topo, 3), "sugestoes": SUGESTOES},
    )


def conversar(usuario, texto: str) -> dict:
    texto = (texto or "").strip()
    if not texto:
        raise ValidationError({"mensagem": "Escreva uma mensagem para o agente."})
    if len(texto) > 2000:
        texto = texto[:2000]
    MensagemAgente.objects.create(usuario=usuario, papel=MensagemAgente.Papel.USUARIO, conteudo=texto)
    resposta, dados = _responder(usuario, texto)
    mensagem = MensagemAgente.objects.create(
        usuario=usuario, papel=MensagemAgente.Papel.AGENTE, conteudo=resposta, dados=dados
    )
    return {
        "id": mensagem.id,
        "papel": mensagem.papel,
        "conteudo": mensagem.conteudo,
        "dados": mensagem.dados,
        "criada_em": mensagem.criada_em.isoformat(),
    }


def conversa(usuario) -> dict:
    mensagens = MensagemAgente.objects.filter(usuario=usuario).order_by("criada_em", "id")[:120]
    return {
        "mensagens": [
            {
                "id": m.id,
                "papel": m.papel,
                "conteudo": m.conteudo,
                "dados": m.dados,
                "criada_em": m.criada_em.isoformat(),
            }
            for m in mensagens
        ]
    }
