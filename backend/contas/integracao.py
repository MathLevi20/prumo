"""
API de integração autorizada (critério 2 do edital: APIs e interoperabilidade).

Autenticação por chave: `Authorization: Bearer prumo_<prefixo>_<segredo>`.
A chave é mostrada uma única vez; o banco guarda apenas o SHA-256.
Cada chave tem escopos e, opcionalmente, um órgão e uma lista de empreendimentos.
"""
import hashlib
import secrets

from django.utils import timezone
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import BasePermission

from .models import ChaveIntegracao


def gerar_chave() -> tuple[str, str, str]:
    prefixo = secrets.token_hex(4)
    segredo = secrets.token_urlsafe(32)
    completa = f"prumo_{prefixo}_{segredo}"
    return completa, prefixo, hashlib.sha256(completa.encode()).hexdigest()


class Integracao:
    """Identidade de uma integração autenticada (não é um usuário humano)."""

    is_authenticated = True
    is_active = True
    interno = False
    administrador = False
    deve_trocar_senha = False

    def __init__(self, chave: ChaveIntegracao):
        self.chave = chave
        self.nome = f"Integração · {chave.nome}"
        self.id = None
        self.pk = None


class ChaveAuthentication(BaseAuthentication):
    def authenticate(self, request):
        cabecalho = request.META.get("HTTP_AUTHORIZATION", "")
        if not cabecalho.startswith("Bearer prumo_"):
            return None
        bruta = cabecalho.removeprefix("Bearer ").strip()
        digest = hashlib.sha256(bruta.encode()).hexdigest()
        chave = ChaveIntegracao.objects.filter(hash=digest, revogada_em__isnull=True).first()
        if chave is None:
            raise exceptions.AuthenticationFailed("Chave de integração inválida ou revogada.")
        ChaveIntegracao.objects.filter(pk=chave.pk).update(ultimo_uso=timezone.now())
        return Integracao(chave), chave

    def authenticate_header(self, request):
        return 'Bearer realm="prumo"'


def exige_escopo(escopo: str):
    class Permissao(BasePermission):
        message = f"A chave não tem o escopo “{escopo}”."

        def has_permission(self, request, view):
            return isinstance(request.user, Integracao) and escopo in request.user.chave.escopos

    return Permissao
