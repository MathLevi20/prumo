"""
Fluxos de negócio: documentos versionados (cap. 8), pendências (cap. 9)
e ciclo de análise em cada órgão (cap. 7).
"""
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .arquivos import sha256_de, validar_arquivo
from .models import (
    Decisao,
    Documento,
    EtapaEmpreendimento,
    Evidencia,
    Exigencia,
    Pendencia,
    Protocolo,
    Resposta,
    SituacaoDocumento,
    VersaoDocumento,
)

SD = SituacaoDocumento.Situacao


# ---------------------------------------------------------------------------
# Documentos
# ---------------------------------------------------------------------------
@transaction.atomic
def enviar_versao(documento: Documento, arquivo, usuario, validade=None) -> VersaoDocumento:
    """Nova versão com SHA-256. A versão anterior passa a 'superada' e continua disponível."""
    validar_arquivo(arquivo)
    Documento.objects.select_for_update().get(pk=documento.pk)
    anterior = documento.versoes.order_by("-numero").first()
    numero = (documento.versoes.aggregate(m=Max("numero"))["m"] or 0) + 1
    versao = VersaoDocumento.objects.create(
        documento=documento,
        numero=numero,
        arquivo=arquivo,
        nome_original=arquivo.name[:255],
        tamanho=arquivo.size,
        sha256=sha256_de(arquivo),
        validade=validade,
        enviado_por=usuario,
    )
    SituacaoDocumento.objects.create(versao=versao, situacao=SD.RECEBIDO, registrado_por=usuario)
    if anterior is not None:
        SituacaoDocumento.objects.create(
            versao=anterior,
            situacao=SD.SUPERADO,
            motivo=f"Substituída pela versão {numero}.",
            registrado_por=usuario,
        )
    return versao


def registrar_situacao_documento(versao: VersaoDocumento, usuario, dados: dict) -> SituacaoDocumento:
    situacao = dados.get("situacao")
    motivo = (dados.get("motivo") or "").strip()
    orgao = dados.get("orgao")
    data_ato = dados.get("data_ato")
    evidencia = (dados.get("evidencia") or "").strip()

    if situacao in (SD.RECEBIDO,):
        raise ValidationError({"situacao": "“Recebido” é registrado automaticamente no envio."})
    if situacao in (SD.DEVOLVIDO, SD.EM_EXIGENCIA, SD.SUPERADO) and not motivo:
        raise ValidationError({"motivo": "Informe o motivo."})
    if situacao == SD.PROTOCOLADO and not (orgao or motivo):
        raise ValidationError({"orgao": "Informe o órgão ou o número do protocolo."})
    if situacao == SD.APROVADO:
        if not usuario.interno:
            raise PermissionDenied("Aprovação pelo órgão só pode ser registrada pela equipe interna.")
        faltando = {
            campo: "Obrigatório para aprovação."
            for campo, valor in (("orgao", orgao), ("data_ato", data_ato), ("evidencia", evidencia))
            if not valor
        }
        if faltando:
            raise ValidationError(faltando)
    if situacao == SD.SUPERADO and not usuario.interno:
        raise PermissionDenied("Somente a equipe marca uma versão como superada manualmente.")

    return SituacaoDocumento.objects.create(
        versao=versao,
        situacao=situacao,
        motivo=motivo,
        orgao=orgao,
        data_ato=data_ato,
        evidencia=evidencia,
        registrado_por=usuario,
    )


# ---------------------------------------------------------------------------
# Pendências
# ---------------------------------------------------------------------------
def adicionar_evidencia(pendencia: Pendencia, usuario, descricao: str, arquivo=None, versao=None) -> Evidencia:
    if not (descricao or "").strip():
        raise ValidationError({"descricao": "Descreva a evidência."})
    dados = {"pendencia": pendencia, "descricao": descricao.strip(), "registrada_por": usuario, "versao_documento": versao}
    if arquivo is not None:
        validar_arquivo(arquivo)
        dados.update(arquivo=arquivo, nome_original=arquivo.name[:255], sha256=sha256_de(arquivo))
    return Evidencia.objects.create(**dados)


@transaction.atomic
def concluir_pendencia(pendencia: Pendencia, usuario, como_atendida: str) -> Pendencia:
    if not pendencia.aberta:
        raise ValidationError({"situacao": "Só pendências em aberto podem ser concluídas."})
    if not pendencia.evidencias.exists():
        raise ValidationError({"evidencias": "Concluir exige ao menos uma evidência (arquivo, versão de documento ou descrição)."})
    if not (como_atendida or "").strip():
        raise ValidationError({"como_atendida": "Descreva como a pendência foi atendida."})
    pendencia.situacao = Pendencia.Situacao.CONCLUIDA
    pendencia.como_atendida = como_atendida.strip()
    pendencia.concluida_em = timezone.now()
    pendencia.concluida_por = usuario
    pendencia.save()
    return pendencia


def cancelar_pendencia(pendencia: Pendencia, usuario, motivo: str) -> Pendencia:
    if not usuario.interno:
        raise PermissionDenied("Somente a equipe pode cancelar pendências.")
    if not (motivo or "").strip():
        raise ValidationError({"motivo": "Informe o motivo do cancelamento."})
    if not pendencia.aberta:
        raise ValidationError({"situacao": "A pendência já está encerrada."})
    pendencia.situacao = Pendencia.Situacao.CANCELADA
    pendencia.motivo = motivo.strip()
    pendencia.save()
    return pendencia


def reabrir_pendencia(pendencia: Pendencia, usuario, motivo: str) -> Pendencia:
    if not usuario.interno:
        raise PermissionDenied("Somente a equipe pode reabrir pendências.")
    if not (motivo or "").strip():
        raise ValidationError({"motivo": "Informe o motivo da reabertura."})
    if pendencia.aberta:
        raise ValidationError({"situacao": "A pendência já está em aberto."})
    pendencia.situacao = Pendencia.Situacao.ABERTA
    pendencia.motivo = motivo.strip()
    pendencia.concluida_em = None
    pendencia.concluida_por = None
    pendencia.save()
    return pendencia


# ---------------------------------------------------------------------------
# Ciclo do órgão: protocolo → exigência → resposta → manifestação → decisão
# ---------------------------------------------------------------------------
def _atualizar_etapa_do_protocolo(protocolo: Protocolo) -> None:
    etapa = protocolo.etapa
    if etapa is None or etapa.resolvida:
        return
    tem_exigencia_aberta = Exigencia.objects.filter(
        protocolo__etapa=etapa, situacao__in=[Exigencia.Situacao.ABERTA, Exigencia.Situacao.NAO_ATENDIDA, Exigencia.Situacao.RESPONDIDA]
    ).exists()
    nova = EtapaEmpreendimento.Situacao.EM_EXIGENCIA if tem_exigencia_aberta else EtapaEmpreendimento.Situacao.EM_ANDAMENTO
    if etapa.situacao != nova:
        etapa.situacao = nova
        etapa.save(update_fields=["situacao", "atualizado_em"])


@transaction.atomic
def registrar_exigencia(protocolo: Protocolo, usuario, dados: dict) -> Exigencia:
    """A exigência vira pendência impeditiva, com o protocolo como fundamento."""
    pendencia = Pendencia.objects.create(
        empreendimento=protocolo.empreendimento,
        etapa=protocolo.etapa,
        titulo=f"Exigência — {protocolo.orgao.nome}",
        descricao=dados["descricao"],
        origem=Pendencia.Origem.EXIGENCIA_ORGAO,
        fundamento=f"Protocolo nº {protocolo.numero} ({protocolo.orgao.nome})",
        protocolo=protocolo,
        responsavel_usuario=dados.get("responsavel_usuario"),
        responsavel_pessoa=dados.get("responsavel_pessoa"),
        prazo=dados.get("prazo_resposta"),
        prioridade=Pendencia.Prioridade.ALTA,
        impeditiva=True,
        proxima_providencia=dados.get("proxima_providencia") or "Preparar e enviar a resposta à exigência",
        criado_por=usuario,
    )
    exigencia = Exigencia.objects.create(
        protocolo=protocolo,
        descricao=dados["descricao"],
        recebida_em=dados["recebida_em"],
        prazo_resposta=dados.get("prazo_resposta"),
        pendencia=pendencia,
        criado_por=usuario,
    )
    protocolo.situacao = Protocolo.Situacao.EM_EXIGENCIA
    protocolo.save(update_fields=["situacao"])
    _atualizar_etapa_do_protocolo(protocolo)
    return exigencia


@transaction.atomic
def registrar_resposta(exigencia: Exigencia, usuario, descricao: str, enviada_em, comprovante=None) -> Resposta:
    if exigencia.situacao == Exigencia.Situacao.ATENDIDA:
        raise ValidationError({"situacao": "Esta exigência já foi considerada atendida."})
    dados = {"exigencia": exigencia, "descricao": descricao, "enviada_em": enviada_em, "registrada_por": usuario}
    if comprovante is not None:
        validar_arquivo(comprovante, "comprovante")
        dados.update(comprovante=comprovante, nome_original=comprovante.name[:255], sha256=sha256_de(comprovante))
    resposta = Resposta.objects.create(**dados)
    exigencia.situacao = Exigencia.Situacao.RESPONDIDA
    exigencia.save(update_fields=["situacao"])
    if exigencia.pendencia:
        exigencia.pendencia.situacao = Pendencia.Situacao.AGUARDANDO
        exigencia.pendencia.proxima_providencia = f"Aguardar manifestação de {exigencia.protocolo.orgao.nome}"
        exigencia.pendencia.save()
    return resposta


@transaction.atomic
def registrar_manifestacao(exigencia: Exigencia, usuario, atendida: bool, texto: str, data, proxima_providencia="") -> Exigencia:
    if exigencia.situacao != Exigencia.Situacao.RESPONDIDA:
        raise ValidationError({"situacao": "Registre a resposta antes da manifestação do órgão."})
    if not texto.strip():
        raise ValidationError({"manifestacao": "Descreva a manifestação do órgão."})
    exigencia.manifestacao = texto.strip()
    exigencia.manifestada_em = data
    pendencia = exigencia.pendencia
    if atendida:
        exigencia.situacao = Exigencia.Situacao.ATENDIDA
        if pendencia and pendencia.aberta:
            Evidencia.objects.create(
                pendencia=pendencia,
                descricao=f"Manifestação de {exigencia.protocolo.orgao.nome} em {data:%d/%m/%Y}: {texto.strip()}",
                registrada_por=usuario,
            )
            concluir_pendencia(pendencia, usuario, "Exigência considerada atendida pelo órgão.")
        protocolo = exigencia.protocolo
        if not protocolo.exigencias.exclude(pk=exigencia.pk).exclude(situacao=Exigencia.Situacao.ATENDIDA).exists():
            protocolo.situacao = Protocolo.Situacao.EM_ANALISE
            protocolo.save(update_fields=["situacao"])
    else:
        exigencia.situacao = Exigencia.Situacao.NAO_ATENDIDA
        if pendencia:
            pendencia.situacao = Pendencia.Situacao.ABERTA
            pendencia.proxima_providencia = proxima_providencia.strip() or "Complementar a resposta conforme a manifestação"
            pendencia.save()
    exigencia.save()
    _atualizar_etapa_do_protocolo(exigencia.protocolo)
    return exigencia


@transaction.atomic
def registrar_decisao(usuario, dados: dict, arquivo, *, como_orgao: bool = False) -> Decisao:
    if not (usuario.interno or como_orgao):
        raise PermissionDenied("Decisões oficiais só são registradas pela equipe interna ou pelo próprio órgão.")
    validar_arquivo(arquivo)
    decisao = Decisao.objects.create(
        **dados,
        arquivo=arquivo,
        nome_original=arquivo.name[:255],
        sha256=sha256_de(arquivo),
        registrada_por=usuario,
    )
    protocolo = decisao.protocolo
    if protocolo is not None:
        protocolo.situacao = (
            Protocolo.Situacao.INDEFERIDO if decisao.tipo == Decisao.Tipo.INDEFERIMENTO else Protocolo.Situacao.DEFERIDO
        )
        protocolo.save(update_fields=["situacao"])
    return decisao
