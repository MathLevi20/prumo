"""
API pública v1 para integrações autorizadas (Hub de Moradia B2G — GovTechs, órgãos e módulos externos).

Somente leitura de situação e pendências, mais o registro de exigências pelo órgão dono da chave.
Arquivos nunca são expostos: apenas metadados e hashes.
"""
from django.http import Http404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from contas.integracao import ChaveAuthentication, exige_escopo

from . import auditoria, fluxos, jornada
from .conformidade import verificar
from .models import Empreendimento, Fase, Pendencia, Protocolo, VinculoDocumento
from .relatorios import pendencia_resumo

TAG = ["Integração v1"]


def _carteira(request):
    chave = request.user.chave
    qs = Empreendimento.objects.filter(situacao="ativo")
    if chave.empreendimentos.exists():
        qs = qs.filter(pk__in=chave.empreendimentos.values("pk"))
    if chave.orgao_id:
        qs = qs.filter(protocolos__orgao_id=chave.orgao_id).distinct()
    return qs


def _emp(request, pk):
    try:
        return _carteira(request).get(pk=pk)
    except (Empreendimento.DoesNotExist, ValueError):
        raise Http404


def _situacao(e):
    etapas = list(e.etapas.prefetch_related("depende_de"))
    fase = jornada.fase_atual(etapas)
    return {
        "id": e.id, "nome": e.nome, "municipio": e.municipio, "uf": e.uf, "modalidade": e.modalidade.nome,
        "fase_atual": fase, "fase_atual_nome": Fase(fase).label if fase else "Concluído",
        "progresso": jornada.progresso(etapas), "fases": jornada.fases_resumo(etapas),
        "latitude": e.latitude, "longitude": e.longitude, "usa_bim": e.usa_bim,
    }


@extend_schema(tags=TAG, summary="Carteira autorizada para a chave, com fase e progresso")
@api_view(["GET"])
@authentication_classes([ChaveAuthentication])
@permission_classes([exige_escopo("carteira:leitura")])
def carteira(request):
    return Response([_situacao(e) for e in _carteira(request).select_related("modalidade")])


@extend_schema(tags=TAG, summary="Situação de um empreendimento: fases, progresso e nota de conformidade")
@api_view(["GET"])
@authentication_classes([ChaveAuthentication])
@permission_classes([exige_escopo("carteira:leitura")])
def situacao(request, pk):
    e = _emp(request, pk)
    dados = _situacao(e)
    conf = verificar(e)
    dados["conformidade"] = {"nota": conf["nota"], "faixa": conf["faixa"], "contagem": conf["contagem"]}
    return Response(dados)


@extend_schema(tags=TAG, summary="Pendências abertas do empreendimento, com responsável, prazo e fundamento")
@api_view(["GET"])
@authentication_classes([ChaveAuthentication])
@permission_classes([exige_escopo("pendencias:leitura")])
def pendencias(request, pk):
    e = _emp(request, pk)
    qs = e.pendencias.filter(situacao__in=Pendencia.ABERTAS).select_related(
        "empreendimento", "etapa", "responsavel_usuario", "responsavel_pessoa", "responsavel_orgao")
    return Response([pendencia_resumo(p) for p in qs])


@extend_schema(tags=TAG, summary="Metadados dos documentos (tipo, versão, situação, SHA-256) — sem arquivos")
@api_view(["GET"])
@authentication_classes([ChaveAuthentication])
@permission_classes([exige_escopo("documentos:leitura")])
def documentos(request, pk):
    e = _emp(request, pk)
    saida = []
    for v in VinculoDocumento.objects.filter(empreendimento=e).select_related("documento__tipo", "etapa"):
        versao = v.documento.versoes.order_by("-numero").first()
        sit = versao.situacoes.order_by("-registrado_em", "-id").first() if versao else None
        saida.append({
            "documento": v.documento_id, "tipo": v.documento.tipo.nome, "etapa": v.etapa.codigo if v.etapa else None,
            "versao": versao.numero if versao else None, "sha256": versao.sha256 if versao else None,
            "validade": versao.validade if versao else None, "situacao": sit.situacao if sit else None,
        })
    return Response(saida)


class ExigenciaEntrada(serializers.Serializer):
    descricao = serializers.CharField()
    recebida_em = serializers.DateField()
    prazo_resposta = serializers.DateField(required=False, allow_null=True)


@extend_schema(tags=TAG, request=ExigenciaEntrada, summary="Órgão registra exigência em protocolo próprio",
               parameters=[OpenApiParameter("pk", int, OpenApiParameter.PATH, description="ID do protocolo")])
@api_view(["POST"])
@authentication_classes([ChaveAuthentication])
@permission_classes([exige_escopo("exigencias:escrita")])
def registrar_exigencia(request, pk):
    chave = request.user.chave
    protocolo = Protocolo.objects.filter(pk=pk, empreendimento__in=_carteira(request)).select_related("orgao", "empreendimento").first()
    if protocolo is None:
        raise Http404
    if protocolo.orgao_id != chave.orgao_id:
        raise PermissionDenied("A chave só registra exigências em protocolos do próprio órgão.")
    ser = ExigenciaEntrada(data=request.data)
    ser.is_valid(raise_exception=True)
    if protocolo.situacao in (Protocolo.Situacao.DEFERIDO, Protocolo.Situacao.INDEFERIDO):
        raise ValidationError({"situacao": "Protocolo já decidido."})
    exigencia = fluxos.registrar_exigencia(protocolo, None, dict(ser.validated_data))
    auditoria.registrar(request, "exigencia", protocolo,
                        f"Exigência recebida via integração ({chave.nome}) no protocolo {protocolo.numero}",
                        empreendimento=protocolo.empreendimento)
    return Response({"exigencia": exigencia.id, "pendencia": exigencia.pendencia_id}, status=201)

