"""
Autorização calculada no servidor, com negação por padrão (RNF-01).

Quem não tem acesso a um empreendimento recebe "não encontrado" (404),
sem revelar que ele existe.
"""
from django.db.models import Q, QuerySet
from django.http import Http404
from rest_framework.exceptions import PermissionDenied

from .models import AcessoEmpreendimento, Empreendimento


def eh_interno(usuario) -> bool:
    return bool(usuario and usuario.is_authenticated and usuario.interno)


def empreendimentos_visiveis(usuario) -> QuerySet:
    if not (usuario and usuario.is_authenticated and usuario.is_active):
        return Empreendimento.objects.none()
    if usuario.interno:
        return Empreendimento.objects.all()
    return Empreendimento.objects.filter(
        acessos__usuario=usuario, acessos__revogado_em__isnull=True
    ).distinct()


def obter_empreendimento(usuario, pk) -> Empreendimento:
    try:
        return empreendimentos_visiveis(usuario).get(pk=pk)
    except (Empreendimento.DoesNotExist, ValueError, TypeError):
        raise Http404


def pode_registrar(usuario, empreendimento) -> bool:
    if eh_interno(usuario):
        return True
    return AcessoEmpreendimento.objects.filter(
        usuario=usuario, empreendimento=empreendimento, revogado_em__isnull=True, pode_registrar=True
    ).exists()


def exigir_registro(usuario, empreendimento) -> None:
    if not pode_registrar(usuario, empreendimento):
        raise PermissionDenied("Seu perfil permite apenas consulta neste empreendimento.")


def exigir_interno(usuario, mensagem: str = "Somente a equipe interna pode registrar esta ação.") -> None:
    if not eh_interno(usuario):
        raise PermissionDenied(mensagem)


def filtro_documentos_visiveis(usuario) -> Q:
    """Documentos de empresas e sócios só aparecem nos empreendimentos a que estão vinculados."""
    if eh_interno(usuario):
        return Q()
    return Q(vinculos__empreendimento__in=empreendimentos_visiveis(usuario))


def atua_como_orgao(usuario, protocolo) -> bool:
    """Perfil Órgão: registra exigências, manifestações e decisões apenas nos protocolos do próprio órgão."""
    return bool(
        usuario and usuario.is_authenticated and getattr(usuario, "papel", None) == "orgao"
        and usuario.orgao_id and usuario.orgao_id == protocolo.orgao_id
        and empreendimentos_visiveis(usuario).filter(pk=protocolo.empreendimento_id).exists()
    )


def exigir_registro_ou_orgao(usuario, protocolo) -> None:
    if not (pode_registrar(usuario, protocolo.empreendimento) or atua_como_orgao(usuario, protocolo)):
        raise PermissionDenied("Seu perfil não permite registrar neste protocolo.")
