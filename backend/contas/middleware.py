import logging

from django.db import DatabaseError

logger = logging.getLogger(__name__)


def _ip(request):
    encaminhado = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if encaminhado:
        return encaminhado.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


class CabecalhosSegurancaMiddleware:
    """Política de conteúdo restritiva e nenhum cache de respostas autenticadas (cap. 12.1)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resposta = self.get_response(request)
        if request.path.startswith("/api/") and not request.path.startswith("/api/docs"):
            resposta.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
            resposta["Cache-Control"] = "no-store, private"
            resposta["Pragma"] = "no-cache"
        resposta.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return resposta


class RegistroAcessoMiddleware:
    """Registra cada acesso autenticado à API com usuário, IP, método e caminho (RNF-04)."""

    IGNORAR = ("/api/auth/csrf",)

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resposta = self.get_response(request)
        usuario = getattr(request, "user", None)
        if (
            request.path.startswith("/api/")
            and not request.path.startswith(self.IGNORAR)
            and usuario is not None
            and usuario.is_authenticated
        ):
            from .models import RegistroAcesso

            try:
                RegistroAcesso.objects.create(
                    usuario=usuario if hasattr(usuario, "_meta") else None,
                    ip=_ip(request),
                    metodo=request.method,
                    caminho=request.get_full_path()[:500],
                    status=resposta.status_code,
                )
            except DatabaseError:  # nunca derruba a resposta por falha no registro
                logger.exception("Falha ao registrar acesso")
        return resposta
