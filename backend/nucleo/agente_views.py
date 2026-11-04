"""Endpoints do Agente Prumo."""
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from . import agente, auditoria


def _id_empreendimento(valor):
    if valor in (None, "", "undefined"):
        return None
    try:
        return int(valor)
    except (TypeError, ValueError):
        raise ValidationError({"empreendimento": "Identificador inválido."})


def _flag(valor) -> bool:
    return str(valor).lower() in ("1", "true", "sim", "on")


@api_view(["GET"])
def visao(request):
    return Response(
        agente.visao(
            request.user,
            _id_empreendimento(request.query_params.get("empreendimento")),
            incluir_edital=_flag(request.query_params.get("edital")),
        )
    )


@api_view(["POST"])
def verificar(request):
    emp = request.data.get("empreendimento") or request.query_params.get("empreendimento")
    incluir = _flag(request.data.get("incluir_edital")) or _flag(request.query_params.get("edital"))
    dados = agente.verificar(request.user, _id_empreendimento(emp), incluir_edital=incluir)
    auditoria.registrar(
        request,
        "agente_verificacao",
        None,
        f"Agente Prumo verificou {dados['resumo']['processos']} processo(s): "
        f"{dados['resumo']['achados']} achado(s), {dados.get('notificacoes_criadas', 0)} notificação(ões) nova(s).",
        entidade="Agente Prumo",
    )
    return Response(dados)


@api_view(["GET"])
def notificacoes(request):
    return Response(
        agente.listar_notificacoes(
            request.user, _id_empreendimento(request.query_params.get("empreendimento"))
        )
    )


@api_view(["GET"])
def conversa(request):
    return Response(agente.conversa(request.user))


@api_view(["POST"])
def conversar(request):
    return Response(agente.conversar(request.user, request.data.get("mensagem", "")), status=201)


@api_view(["GET"])
def edital(request):
    emp = _id_empreendimento(request.query_params.get("empreendimento"))
    if emp is None:
        raise ValidationError({"empreendimento": "Informe o empreendimento para validar o dossiê."})
    from .acesso import obter_empreendimento

    return Response(agente.validar_edital(obter_empreendimento(request.user, emp)))


@api_view(["POST"])
def ler_notificacao(request, pk):
    return Response(agente.marcar_lida(request.user, pk))


@api_view(["POST"])
def ler_notificacoes(request):
    return Response({"atualizadas": agente.marcar_todas_lidas(request.user)})
