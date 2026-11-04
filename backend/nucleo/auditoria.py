"""Histórico imutável de alterações relevantes, com antes e depois (RF-27)."""
import json
from decimal import Decimal

from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.forms.models import model_to_dict

from .models import Evento


def ip_do_pedido(request) -> str | None:
    if request is None:
        return None
    encaminhado = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if encaminhado:
        return encaminhado.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


def foto(instancia: models.Model | None) -> dict | None:
    """Retrato serializável de um registro (sem arquivos binários)."""
    if instancia is None:
        return None
    dados = model_to_dict(instancia)
    limpo = {}
    for chave, valor in dados.items():
        if hasattr(valor, "name") and hasattr(valor, "url"):
            valor = getattr(valor, "name", None)
        elif isinstance(valor, list):
            valor = [getattr(v, "pk", v) for v in valor]
        elif isinstance(valor, models.Model):
            valor = valor.pk
        elif isinstance(valor, Decimal):
            valor = str(valor)
        limpo[chave] = valor
    return json.loads(json.dumps(limpo, cls=DjangoJSONEncoder))


def registrar(
    request,
    acao: str,
    instancia: models.Model | None,
    descricao: str,
    *,
    empreendimento=None,
    antes: dict | None = None,
    depois: dict | None = None,
    entidade: str | None = None,
) -> Evento:
    usuario = getattr(request, "user", None)
    if usuario is not None and (not usuario.is_authenticated or not hasattr(usuario, "_meta")):
        usuario = None
    if empreendimento is None and instancia is not None:
        empreendimento = getattr(instancia, "empreendimento", None)
    return Evento.objects.create(
        empreendimento=empreendimento,
        usuario=usuario,
        acao=acao,
        entidade=entidade or (instancia._meta.verbose_name if instancia is not None else ""),
        entidade_id=str(instancia.pk) if instancia is not None and instancia.pk else "",
        descricao=descricao[:500],
        antes=antes,
        depois=depois,
        ip=ip_do_pedido(request),
    )
