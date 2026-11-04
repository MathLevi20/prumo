from django.contrib import admin
from django.urls import include, path
from rest_framework.permissions import AllowAny
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from contas import views as contas
from incorporacao import views as incorporacao
from nucleo import agente_views
from nucleo import api_v1
from nucleo import views as nucleo

router = DefaultRouter(trailing_slash=False)
router.register("usuarios", contas.UsuarioViewSet, basename="usuario")
router.register("chaves-integracao", contas.ChaveViewSet, basename="chave")
router.register("acessos", nucleo.AcessoViewSet, basename="acesso")
router.register("orgaos", nucleo.OrgaoViewSet)
router.register("modalidades", nucleo.ModalidadeViewSet)
router.register("tipos-documento", nucleo.TipoDocumentoViewSet)
router.register("modelos-jornada", nucleo.ModeloJornadaViewSet)
router.register("empresas", nucleo.EmpresaViewSet, basename="empresa")
router.register("vinculos-societarios", nucleo.VinculoSocietarioViewSet)
router.register("pessoas", nucleo.PessoaViewSet)
router.register("empreendimentos", nucleo.EmpreendimentoViewSet, basename="empreendimento")
router.register("participacoes", nucleo.ParticipacaoViewSet)
router.register("etapas", nucleo.EtapaViewSet, basename="etapa")
router.register("documentos", nucleo.DocumentoViewSet, basename="documento")
router.register("pendencias", nucleo.PendenciaViewSet, basename="pendencia")
router.register("protocolos", nucleo.ProtocoloViewSet, basename="protocolo")
router.register("decisoes", nucleo.DecisaoViewSet, basename="decisao")
router.register("reunioes", nucleo.ReuniaoViewSet, basename="reuniao")
router.register("terrenos", incorporacao.TerrenoViewSet, basename="terreno")
router.register("tipologias", incorporacao.TipologiaViewSet, basename="tipologia")
router.register("unidades", incorporacao.UnidadeViewSet, basename="unidade")

api = [
    path("auth/csrf", contas.csrf),
    path("auth/entrar", contas.entrar),
    path("auth/entrar/codigo", contas.entrar_mfa),
    path("auth/mfa/configurar", contas.mfa_configurar),
    path("auth/mfa/ativar", contas.mfa_ativar),
    path("auth/mfa/desativar", contas.mfa_desativar),
    path("auth/sair", contas.sair),
    path("auth/eu", contas.eu),
    path("auth/trocar-senha", contas.trocar_senha),
    path("equipe", contas.equipe),
    path("painel", nucleo.painel),
    path("mesa-orgao", nucleo.mesa_orgao),
    path("avisos", nucleo.avisos),
    path("analise", nucleo.analise),
    path("agente/visao", agente_views.visao),
    path("agente/verificar", agente_views.verificar),
    path("agente/notificacoes", agente_views.notificacoes),
    path("agente/conversa", agente_views.conversa),
    path("agente/chat", agente_views.conversar),
    path("agente/edital", agente_views.edital),
    path("agente/notificacoes/<int:pk>/ler", agente_views.ler_notificacao),
    path("agente/notificacoes/ler", agente_views.ler_notificacoes),
    path("v1/empreendimentos", api_v1.carteira),
    path("v1/empreendimentos/<int:pk>", api_v1.situacao),
    path("v1/empreendimentos/<int:pk>/pendencias", api_v1.pendencias),
    path("v1/empreendimentos/<int:pk>/documentos", api_v1.documentos),
    path("v1/protocolos/<int:pk>/exigencias", api_v1.registrar_exigencia),
    path("schema", SpectacularAPIView.as_view(permission_classes=[AllowAny]), name="schema"),
    path("docs", SpectacularSwaggerView.as_view(url_name="schema", permission_classes=[AllowAny]), name="docs"),
    path("prazos", nucleo.prazos),
    path("responsaveis", nucleo.responsaveis),
    path("whatsapp", nucleo.whatsapp),
    path("indicadores", nucleo.indicadores),
    path("historico", nucleo.historico),
    path("exportar/<str:tipo>.csv", nucleo.exportar_csv),
    path("requisitos/<int:pk>", nucleo.requisito_nao_se_aplica),
    path("versoes/<int:pk>/situacao", nucleo.versao_situacao),
    path("versoes/<int:pk>/arquivo", nucleo.versao_download),
    path("evidencias/<int:pk>/arquivo", nucleo.evidencia_download),
    path("exigencias/<int:pk>/resposta", nucleo.exigencia_resposta),
    path("exigencias/<int:pk>/manifestacao", nucleo.exigencia_manifestacao),
    path("respostas/<int:pk>/comprovante", nucleo.resposta_comprovante),
    path("", include(router.urls)),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(api)),
]

admin.site.site_header = "Prumo · Administração técnica"
admin.site.site_title = "Prumo"
