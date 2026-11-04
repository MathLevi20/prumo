import csv
import json
from datetime import datetime, time

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from contas.permissoes import SomenteAdministrador, SomenteInterno

from . import auditoria, fluxos, jornada, relatorios
from . import agente, bim as bim_mod, dossie
from . import analise as analise_mod
from . import conformidade
from .acesso import (
    atua_como_orgao,
    exigir_registro_ou_orgao,
    eh_interno,
    empreendimentos_visiveis,
    exigir_interno,
    exigir_registro,
    obter_empreendimento,
)
from .arquivos import resposta_download
from .models import (
    AcessoEmpreendimento,
    Decisao,
    Documento,
    Empreendimento,
    Empresa,
    EtapaEmpreendimento,
    EtapaModelo,
    Evento,
    Evidencia,
    Exigencia,
    MedicaoIndicador,
    ModeloJornada,
    Modalidade,
    Orgao,
    Participacao,
    Pendencia,
    Pessoa,
    Protocolo,
    RequisitoDocumental,
    Resposta,
    Reuniao,
    SituacaoDocumento,
    TipoDocumento,
    VersaoDocumento,
    VinculoDocumento,
    VinculoSocietario,
)
from .serializers import (
    AcessoEmpreendimentoSerializer,
    DecisaoSerializer,
    DocumentoDetalheSerializer,
    DocumentoSerializer,
    EmpreendimentoSerializer,
    EmpresaSerializer,
    EtapaEmpreendimentoSerializer,
    EtapaModeloSerializer,
    EventoSerializer,
    ExigenciaSerializer,
    MedicaoIndicadorSerializer,
    ModeloJornadaSerializer,
    ModalidadeSerializer,
    NovaEtapaSerializer,
    NovoDocumentoSerializer,
    OrgaoSerializer,
    ParticipacaoSerializer,
    PendenciaSerializer,
    PessoaSerializer,
    ProtocoloSerializer,
    ReuniaoSerializer,
    SituacaoDocumentoSerializer,
    TipoDocumentoSerializer,
    VinculoSocietarioSerializer,
    contexto_etapas,
)


def _data(valor, campo):
    if not valor:
        raise ValidationError({campo: "Informe a data."})
    d = parse_date(str(valor))
    if d is None:
        raise ValidationError({campo: "Data inválida (use AAAA-MM-DD)."})
    return d


def _filtrar_empreendimento(request, qs, campo="empreendimento"):
    emp_id = request.query_params.get("empreendimento")
    if emp_id:
        emp = obter_empreendimento(request.user, emp_id)
        qs = qs.filter(**{campo: emp})
    return qs


# ---------------------------------------------------------------------------
# Cadastros de apoio (leitura para todos; escrita só administrador)
# ---------------------------------------------------------------------------
class ApoioViewSet(viewsets.ModelViewSet):
    def get_permissions(self):
        if self.action in ("list", "retrieve", "etapas"):
            return super().get_permissions()
        return [SomenteAdministrador()]

    def perform_create(self, serializer):
        obj = serializer.save()
        auditoria.registrar(self.request, "criacao", obj, f"Cadastro de apoio criado: {obj}", depois=auditoria.foto(obj))

    def perform_update(self, serializer):
        antes = auditoria.foto(serializer.instance)
        obj = serializer.save()
        auditoria.registrar(self.request, "alteracao", obj, f"Cadastro de apoio alterado: {obj}", antes=antes, depois=auditoria.foto(obj))

    def perform_destroy(self, instance):
        raise PermissionDenied("Cadastros de apoio não são apagados; mantenha o histórico.")


class OrgaoViewSet(ApoioViewSet):
    queryset = Orgao.objects.all()
    serializer_class = OrgaoSerializer
    search_fields = ["nome"]


class ModalidadeViewSet(ApoioViewSet):
    queryset = Modalidade.objects.all()
    serializer_class = ModalidadeSerializer


class TipoDocumentoViewSet(ApoioViewSet):
    queryset = TipoDocumento.objects.all()
    serializer_class = TipoDocumentoSerializer
    filterset_fields = ["titular", "fase"]
    search_fields = ["nome"]


class ModeloJornadaViewSet(ApoioViewSet):
    queryset = ModeloJornada.objects.all()
    serializer_class = ModeloJornadaSerializer

    @action(detail=True)
    def etapas(self, request, pk=None):
        modelo = self.get_object()
        etapas = modelo.etapas.prefetch_related("depende_de", "documentos_esperados")
        return Response(EtapaModeloSerializer(etapas, many=True).data)

    @action(detail=True, methods=["post"], url_path="nova-versao")
    @transaction.atomic
    def nova_versao(self, request, pk=None):
        """Modelo ativo não é editado: cria-se um rascunho com nova versão."""
        origem = self.get_object()
        versao = (ModeloJornada.objects.filter(nome=origem.nome).order_by("-versao").first().versao) + 1
        novo = ModeloJornada.objects.create(nome=origem.nome, versao=versao, descricao=origem.descricao)
        mapa = {}
        for e in origem.etapas.all():
            copia = EtapaModelo.objects.create(
                modelo=novo, codigo=e.codigo, nome=e.nome, fase=e.fase, ordem=e.ordem, quem_age=e.quem_age,
                condicao=e.condicao, classificacao=e.classificacao, fonte=e.fonte, descricao=e.descricao,
            )
            copia.documentos_esperados.set(e.documentos_esperados.all())
            mapa[e.id] = copia
        for e in origem.etapas.prefetch_related("depende_de"):
            mapa[e.id].depende_de.set([mapa[d.id] for d in e.depende_de.all()])
        auditoria.registrar(request, "criacao", novo, f"Nova versão do modelo de jornada: {novo}")
        return Response(ModeloJornadaSerializer(novo).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def ativar(self, request, pk=None):
        modelo = self.get_object()
        ModeloJornada.objects.filter(nome=modelo.nome, situacao=ModeloJornada.Situacao.ATIVO).exclude(pk=modelo.pk).update(
            situacao=ModeloJornada.Situacao.ARQUIVADO
        )
        modelo.situacao = ModeloJornada.Situacao.ATIVO
        modelo.save(update_fields=["situacao"])
        auditoria.registrar(request, "alteracao", modelo, f"Modelo de jornada ativado: {modelo}")
        return Response(ModeloJornadaSerializer(modelo).data)


# ---------------------------------------------------------------------------
# Empresas e pessoas (equipe interna)
# ---------------------------------------------------------------------------
class CadastroInternoViewSet(viewsets.ModelViewSet):
    permission_classes = [SomenteInterno]
    http_method_names = ["get", "post", "patch", "put", "head", "options"]

    def perform_create(self, serializer):
        obj = serializer.save()
        auditoria.registrar(self.request, "criacao", obj, f"{obj._meta.verbose_name.capitalize()} cadastrada: {obj}", depois=auditoria.foto(obj))

    def perform_update(self, serializer):
        antes = auditoria.foto(serializer.instance)
        obj = serializer.save()
        auditoria.registrar(self.request, "alteracao", obj, f"{obj._meta.verbose_name.capitalize()} alterada: {obj}", antes=antes, depois=auditoria.foto(obj))


class EmpresaViewSet(CadastroInternoViewSet):
    serializer_class = EmpresaSerializer
    filterset_fields = ["tipo", "municipio"]
    search_fields = ["razao_social", "nome_fantasia", "cnpj"]

    def get_queryset(self):
        return Empresa.objects.annotate(total_empreendimentos=Count("empreendimentos", distinct=True))

    @action(detail=True)
    def socios(self, request, pk=None):
        empresa = self.get_object()
        vinculos = empresa.socios.select_related("socio_pessoa", "socio_empresa")
        return Response(VinculoSocietarioSerializer(vinculos, many=True).data)


class VinculoSocietarioViewSet(CadastroInternoViewSet):
    serializer_class = VinculoSocietarioSerializer
    queryset = VinculoSocietario.objects.select_related("socio_pessoa", "socio_empresa")
    filterset_fields = ["empresa"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def perform_destroy(self, instance):
        auditoria.registrar(self.request, "exclusao", instance, f"Vínculo societário removido: {instance.socio_pessoa or instance.socio_empresa} em {instance.empresa}", antes=auditoria.foto(instance))
        instance.delete()


class PessoaViewSet(CadastroInternoViewSet):
    serializer_class = PessoaSerializer
    queryset = Pessoa.objects.all()
    filterset_fields = ["atuacao"]
    search_fields = ["nome", "cpf", "email", "registro_profissional"]


# ---------------------------------------------------------------------------
# Empreendimentos
# ---------------------------------------------------------------------------
class EmpreendimentoViewSet(viewsets.ModelViewSet):
    serializer_class = EmpreendimentoSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["situacao", "empresa", "municipio", "modalidade", "responsavel_interno"]
    search_fields = ["nome", "empresa__razao_social", "empresa__nome_fantasia", "municipio"]

    def get_queryset(self):
        return empreendimentos_visiveis(self.request.user).select_related(
            "empresa", "modalidade", "modelo_jornada", "responsavel_interno"
        )

    @transaction.atomic
    def perform_create(self, serializer):
        exigir_interno(self.request.user, "Somente a equipe interna cria empreendimentos.")
        emp = serializer.save(criado_por=self.request.user)
        total = jornada.aplicar_modelo(emp)
        Participacao.objects.create(
            empreendimento=emp, empresa=emp.empresa,
            papel=Participacao.Papel.SPE if emp.empresa.tipo == Empresa.Tipo.SPE else Participacao.Papel.INCORPORADORA,
        )
        auditoria.registrar(
            self.request, "criacao", emp, f"Empreendimento criado com {total} etapas ({emp.modelo_jornada})",
            empreendimento=emp, depois=auditoria.foto(emp),
        )

    def perform_update(self, serializer):
        exigir_interno(self.request.user)
        antes = auditoria.foto(serializer.instance)
        caracteristicas = ["terreno_proprio", "possui_spe", "patrimonio_afetacao", "financiamento_caixa", "terreno_a_regularizar"]
        mudou = [c for c in caracteristicas if c in serializer.validated_data and serializer.validated_data[c] != getattr(serializer.instance, c)]
        emp = serializer.save()
        descricao = "Dados do empreendimento alterados"
        if mudou:
            descricao += ". Características alteradas: revise as etapas “não se aplica” na jornada"
        auditoria.registrar(self.request, "alteracao", emp, descricao, empreendimento=emp, antes=antes, depois=auditoria.foto(emp))

    @action(detail=True)
    def resumo(self, request, pk=None):
        return Response(relatorios.seis_perguntas(self.get_object()))

    @action(detail=True, url_path="conformidade")
    def verificar_conformidade(self, request, pk=None):
        """Verificação automática de regras (rule-checking)."""
        return Response(conformidade.verificar(self.get_object()))

    @action(detail=True, methods=["get", "post"])
    def etapas(self, request, pk=None):
        emp = self.get_object()
        if request.method == "POST":
            exigir_interno(request.user, "Somente a equipe inclui etapas na jornada.")
            dados = NovaEtapaSerializer(data=request.data)
            dados.is_valid(raise_exception=True)
            d = dados.validated_data
            if emp.etapas.filter(codigo=d["codigo"]).exists():
                raise ValidationError({"codigo": "Já existe uma etapa com este código."})
            ultima = emp.etapas.filter(fase=d["fase"]).order_by("-ordem").first()
            with transaction.atomic():
                etapa = EtapaEmpreendimento.objects.create(
                    empreendimento=emp, codigo=d["codigo"], nome=d["nome"], fase=d["fase"],
                    ordem=(ultima.ordem if ultima else 999) + 1, quem_age=d.get("quem_age", ""),
                    classificacao="metodo", fonte="Incluída pela equipe neste empreendimento",
                )
                deps = list(emp.etapas.filter(id__in=d.get("depende_de", [])))
                jornada.definir_dependencias(etapa, deps)
            auditoria.registrar(request, "criacao", etapa, f"Etapa incluída: {etapa}", empreendimento=emp)
        etapas = emp.etapas.prefetch_related(
            "depende_de", Prefetch("requisitos", queryset=RequisitoDocumental.objects.select_related("tipo_documento")),
            "pendencias",
        ).select_related("responsavel", "concluida_por")
        return Response(EtapaEmpreendimentoSerializer(etapas, many=True, context=contexto_etapas(emp)).data)

    @action(detail=True, methods=["get", "post"])
    def participantes(self, request, pk=None):
        emp = self.get_object()
        if request.method == "POST":
            exigir_interno(request.user)
            ser = ParticipacaoSerializer(data=request.data)
            ser.is_valid(raise_exception=True)
            part = ser.save(empreendimento=emp)
            auditoria.registrar(request, "criacao", part, f"Participante incluído: {part.empresa or part.pessoa} como {part.get_papel_display()}", empreendimento=emp)
        parts = emp.participacoes.select_related("empresa", "pessoa").order_by("papel")
        return Response(ParticipacaoSerializer(parts, many=True).data)

    @action(detail=True)
    def relatorio(self, request, pk=None):
        emp = self.get_object()
        auditoria.registrar(request, "texto_gerado", emp, "Relatório de andamento gerado", empreendimento=emp, entidade="relatório")
        return Response(relatorios.relatorio_andamento(emp))

    @action(detail=True, url_path="resumo-reuniao")
    def resumo_reuniao(self, request, pk=None):
        emp = self.get_object()
        desde_param = parse_date(request.query_params.get("desde", "") or "")
        if desde_param:
            desde = timezone.make_aware(datetime.combine(desde_param, time.min))
        else:
            ultima = relatorios.ultima_reuniao(emp)
            desde = ultima.data if ultima else emp.criado_em
        texto = relatorios.texto_resumo_reuniao(emp, timezone.localtime(desde))
        auditoria.registrar(request, "texto_gerado", emp, "Resumo para reunião gerado", empreendimento=emp, entidade="resumo")
        return Response({"texto": texto, "desde": desde})

    @action(detail=True)
    def historico(self, request, pk=None):
        emp = self.get_object()
        eventos = Evento.objects.filter(empreendimento=emp).select_related("usuario")[:300]
        return Response(EventoSerializer(eventos, many=True).data)

    @action(detail=True)
    def exportar(self, request, pk=None):
        """JSON do empreendimento: todos os registros autorizados, sem o conteúdo dos arquivos."""
        emp = self.get_object()
        ctx = contexto_etapas(emp)
        documentos = Documento.objects.filter(vinculos__empreendimento=emp).prefetch_related(
            "versoes__situacoes", "vinculos__empreendimento", "vinculos__etapa"
        ).select_related("tipo", "empresa", "pessoa", "empreendimento")
        dados = {
            "gerado_em": timezone.now(),
            "gerado_por": request.user.nome,
            "empreendimento": EmpreendimentoSerializer(emp, context={"request": request}).data,
            "participantes": ParticipacaoSerializer(emp.participacoes.all(), many=True).data,
            "etapas": EtapaEmpreendimentoSerializer(emp.etapas.all(), many=True, context=ctx).data,
            "documentos": DocumentoDetalheSerializer(documentos, many=True, context={"empreendimentos_visiveis": {emp.id}}).data,
            "pendencias": PendenciaSerializer(emp.pendencias.all(), many=True).data,
            "protocolos": ProtocoloSerializer(emp.protocolos.all(), many=True).data,
            "decisoes": DecisaoSerializer(emp.decisoes.all(), many=True).data,
            "reunioes": ReuniaoSerializer(emp.reunioes.all(), many=True).data,
            "historico": EventoSerializer(emp.eventos.all()[:2000], many=True).data,
        }
        auditoria.registrar(request, "exportacao", emp, "Exportação JSON do empreendimento", empreendimento=emp, entidade="exportação")
        resposta = HttpResponse(
            json.dumps(dados, cls=DjangoJSONEncoder, ensure_ascii=False, indent=2), content_type="application/json; charset=utf-8"
        )
        resposta["Content-Disposition"] = f'attachment; filename="empreendimento-{emp.id}.json"'
        return resposta

    @action(detail=True, url_path="pacote-dossie")
    def pacote_dossie(self, request, pk=None):
        """Gera e baixa o pacote .zip do dossiê com Manifesto Auditável SHA-256 e Folha de Rosto."""
        emp = self.get_object()
        etapa_id = request.query_params.get("etapa")
        protocolo_id = request.query_params.get("protocolo")
        escopo = request.query_params.get("escopo") or "completo"
        nome_zip, conteudo_zip, manifesto = dossie.gerar_pacote_zip(
            emp,
            request.user,
            etapa_id=int(etapa_id) if etapa_id and str(etapa_id).isdigit() else None,
            protocolo_id=int(protocolo_id) if protocolo_id and str(protocolo_id).isdigit() else None,
            escopo=escopo,
        )
        auditoria.registrar(
            request,
            "exportacao",
            emp,
            f"Pacote do dossiê (.zip) gerado: {manifesto['escopo']} ({manifesto['resumo']['total_documentos']} documento(s))",
            empreendimento=emp,
            entidade="dossiê",
        )
        resposta = HttpResponse(conteudo_zip, content_type="application/zip")
        resposta["Content-Disposition"] = f'attachment; filename="{nome_zip}"'
        return resposta

    @action(detail=True, methods=["get", "post"], url_path="declaracao-edital")
    def declaracao_edital(self, request, pk=None):
        """Gera ou vincula automaticamente declarações padronizadas do Item 9 do Edital CAIXA LC 0243/7081-2026."""
        emp = self.get_object()
        tipo = request.query_params.get("tipo") or request.data.get("tipo") or "menor_aprendiz"
        if request.method == "GET":
            nome_arq, html_doc = dossie.gerar_declaracao_edital_html(emp, str(tipo))
            resposta = HttpResponse(html_doc, content_type="text/html; charset=utf-8")
            if request.query_params.get("download") == "1":
                resposta["Content-Disposition"] = f'attachment; filename="{nome_arq}"'
            return resposta
        exigir_registro(request.user, emp)
        doc = dossie.vincular_declaracao_edital(emp, request.user, str(tipo))
        auditoria.registrar(
            request,
            "criacao",
            doc,
            f"Declaração do Edital CAIXA gerada e vinculada: {doc.titulo}",
            empreendimento=emp,
        )
        return Response(agente.validar_edital(emp), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="bim")
    def bim(self, request, pk=None):
        """Resumo de modelos BIM/IFC (CDE ISO 19650) ou geração de modelo IFC4 paramétrico do empreendimento."""
        emp = self.get_object()
        if request.method == "GET":
            return Response(bim_mod.resumo_bim_empreendimento(emp))
        exigir_registro(request.user, emp)
        from django.core.files.base import ContentFile
        from .models import Classificacao, Fase, Titular

        ifc_bytes = bim_mod.gerar_ifc_empreendimento(emp)
        tipo_doc = (
            TipoDocumento.objects.filter(nome__icontains="arquitetônico").first()
            or TipoDocumento.objects.filter(titular=Titular.EMPREENDIMENTO).first()
        )
        if tipo_doc is None:
            tipo_doc = TipoDocumento.objects.create(
                nome="Projeto arquitetônico (BIM/IFC)",
                titular=Titular.EMPREENDIMENTO,
                fase=Fase.PROJETOS,
                classificacao=Classificacao.NORMA,
                fonte="ISO 19650 / Edital CAIXA LC 0243/7081-2026",
            )
        doc = (
            Documento.objects.filter(vinculos__empreendimento=emp, titulo__icontains="Modelo BIM IFC4")
            .order_by("-id")
            .first()
        )
        etapa_proj = emp.etapas.filter(fase="projetos").first()
        with transaction.atomic():
            if doc is None:
                doc = Documento.objects.create(
                    tipo=tipo_doc,
                    titulo=f"Modelo BIM IFC4 — {emp.nome}",
                    titular=Titular.EMPREENDIMENTO,
                    empreendimento=emp,
                    observacao="Modelo IFC4 paramétrico gerado para validação CDE (ISO 19650).",
                    criado_por=request.user,
                )
            nome_ifc = f"{dossie._slug(emp.nome)}_federado.ifc"
            versao = fluxos.enviar_versao(doc, ContentFile(ifc_bytes, name=nome_ifc), request.user)
            VinculoDocumento.objects.get_or_create(
                documento=doc, empreendimento=emp, defaults={"etapa": etapa_proj}
            )
            if not emp.usa_bim:
                emp.usa_bim = True
                emp.save(update_fields=["usa_bim"])
        auditoria.registrar(
            request,
            "criacao",
            doc,
            f"Modelo BIM/IFC4 gerado e vinculado: {doc} (v{versao.numero}, SHA-256 {versao.sha256[:12]}…)",
            empreendimento=emp,
        )
        return Response(bim_mod.resumo_bim_empreendimento(emp), status=status.HTTP_201_CREATED)


class ParticipacaoViewSet(mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [SomenteInterno]
    queryset = Participacao.objects.all()

    def perform_destroy(self, instance):
        auditoria.registrar(self.request, "exclusao", instance, f"Participante removido: {instance.empresa or instance.pessoa}", antes=auditoria.foto(instance))
        instance.delete()


# ---------------------------------------------------------------------------
# Etapas
# ---------------------------------------------------------------------------
class EtapaViewSet(mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = EtapaEmpreendimentoSerializer
    http_method_names = ["get", "patch", "post", "head", "options"]

    def get_queryset(self):
        return EtapaEmpreendimento.objects.filter(
            empreendimento__in=empreendimentos_visiveis(self.request.user)
        ).select_related("empreendimento", "responsavel", "concluida_por").prefetch_related("depende_de", "requisitos__tipo_documento", "pendencias")

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.kwargs.get("pk"):
            etapa = EtapaEmpreendimento.objects.filter(pk=self.kwargs["pk"]).select_related("empreendimento").first()
            if etapa:
                ctx.update(contexto_etapas(etapa.empreendimento))
        return ctx

    def perform_update(self, serializer):
        exigir_registro(self.request.user, serializer.instance.empreendimento)
        permitidos = {"responsavel", "prazo", "quem_age"}
        extras = set(serializer.validated_data) - permitidos
        if extras:
            raise ValidationError({c: "Use as ações próprias para alterar este campo." for c in extras})
        antes = auditoria.foto(serializer.instance)
        etapa = serializer.save()
        auditoria.registrar(self.request, "alteracao", etapa, f"Etapa {etapa.codigo} atualizada (responsável/prazo)", antes=antes, depois=auditoria.foto(etapa))

    def _responder(self, etapa):
        etapa = self.get_queryset().get(pk=etapa.pk)
        return Response(EtapaEmpreendimentoSerializer(etapa, context=contexto_etapas(etapa.empreendimento)).data)

    @action(detail=True, methods=["post"])
    def situacao(self, request, pk=None):
        etapa = self.get_object()
        exigir_registro(request.user, etapa.empreendimento)
        antes = auditoria.foto(etapa)
        situacao_anterior = etapa.get_situacao_display()
        marcadas = jornada.alterar_situacao(
            etapa, request.data.get("situacao", ""), request.user,
            evidencia=request.data.get("evidencia", "") or "", motivo=request.data.get("motivo", "") or "",
        )
        descricao = f"Etapa {etapa.codigo} · {situacao_anterior} → {etapa.get_situacao_display()}"
        if marcadas:
            descricao += f". Marcadas para revisão: {', '.join(marcadas)}"
        auditoria.registrar(request, "situacao", etapa, descricao, antes=antes, depois=auditoria.foto(etapa))
        return self._responder(etapa)

    @action(detail=True, methods=["post"])
    def dependencias(self, request, pk=None):
        etapa = self.get_object()
        exigir_interno(request.user, "Somente a equipe ajusta dependências.")
        ids = request.data.get("depende_de", [])
        deps = list(EtapaEmpreendimento.objects.filter(empreendimento=etapa.empreendimento, id__in=ids))
        antes = [d.codigo for d in etapa.depende_de.all()]
        jornada.definir_dependencias(etapa, deps)
        auditoria.registrar(request, "alteracao", etapa, f"Dependências da etapa {etapa.codigo} ajustadas",
                            antes={"depende_de": antes}, depois={"depende_de": [d.codigo for d in deps]})
        return self._responder(etapa)

    @action(detail=True, methods=["post"], url_path="confirmar-revisao")
    def confirmar_revisao(self, request, pk=None):
        etapa = self.get_object()
        exigir_registro(request.user, etapa.empreendimento)
        if not etapa.revisar:
            raise ValidationError({"revisar": "A etapa não está marcada para revisão."})
        observacao = (request.data.get("observacao") or "").strip()
        if not observacao:
            raise ValidationError({"observacao": "Descreva o que foi revisado."})
        etapa.revisar = False
        etapa.save(update_fields=["revisar", "atualizado_em"])
        auditoria.registrar(request, "revisao", etapa, f"Revisão da etapa {etapa.codigo} confirmada: {observacao}")
        return self._responder(etapa)


@api_view(["PATCH"])
def requisito_nao_se_aplica(request, pk):
    """Documento esperado que não se aplica ao caso: a equipe marca com o motivo."""
    requisito = get_object_or_404(
        RequisitoDocumental.objects.select_related("etapa__empreendimento", "tipo_documento"),
        pk=pk, etapa__empreendimento__in=empreendimentos_visiveis(request.user),
    )
    exigir_interno(request.user)
    nao_aplica = bool(request.data.get("nao_se_aplica"))
    motivo = (request.data.get("motivo") or "").strip()
    if nao_aplica and not motivo:
        raise ValidationError({"motivo": "Informe o motivo."})
    requisito.nao_se_aplica = nao_aplica
    requisito.motivo = motivo if nao_aplica else ""
    requisito.save()
    auditoria.registrar(
        request, "alteracao", requisito,
        f"Documento esperado “{requisito.tipo_documento.nome}” na etapa {requisito.etapa.codigo}: "
        + ("não se aplica — " + motivo if nao_aplica else "volta a ser exigido"),
        empreendimento=requisito.etapa.empreendimento, entidade="requisito documental",
    )
    return Response({"id": requisito.id, "nao_se_aplica": requisito.nao_se_aplica, "motivo": requisito.motivo})


# ---------------------------------------------------------------------------
# Documentos
# ---------------------------------------------------------------------------
class DocumentoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    filterset_fields = ["tipo", "titular", "empresa", "pessoa"]
    search_fields = ["titulo", "tipo__nome"]

    def get_serializer_class(self):
        return DocumentoDetalheSerializer if self.action == "retrieve" else DocumentoSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if not eh_interno(self.request.user):
            ctx["empreendimentos_visiveis"] = set(empreendimentos_visiveis(self.request.user).values_list("id", flat=True))
        return ctx

    def get_queryset(self):
        qs = Documento.objects.select_related("tipo", "empresa", "pessoa", "empreendimento").prefetch_related(
            Prefetch("versoes", queryset=VersaoDocumento.objects.select_related("enviado_por").prefetch_related(
                Prefetch("situacoes", queryset=SituacaoDocumento.objects.select_related("orgao", "registrado_por").order_by("-registrado_em", "-id"))
            )),
            "vinculos__empreendimento", "vinculos__etapa",
        )
        if not eh_interno(self.request.user):
            qs = qs.filter(vinculos__empreendimento__in=empreendimentos_visiveis(self.request.user))
        emp_id = self.request.query_params.get("empreendimento")
        if emp_id:
            qs = qs.filter(vinculos__empreendimento=obter_empreendimento(self.request.user, emp_id))
        etapa_id = self.request.query_params.get("etapa")
        if etapa_id:
            qs = qs.filter(vinculos__etapa_id=etapa_id)
        return qs.distinct()

    def create(self, request, *args, **kwargs):
        ser = NovoDocumentoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        emp = obter_empreendimento(request.user, d["empreendimento"]) if d.get("empreendimento") else None
        if emp is not None:
            exigir_registro(request.user, emp)
        else:
            exigir_interno(request.user, "Documentos de empresas e pessoas são cadastrados pela equipe.")
        etapa = None
        if d.get("etapa"):
            if emp is None:
                raise ValidationError({"etapa": "Informe o empreendimento da etapa."})
            etapa = get_object_or_404(EtapaEmpreendimento, pk=d["etapa"], empreendimento=emp)
        with transaction.atomic():
            doc = Documento.objects.create(
                tipo=d["tipo"], titulo=d.get("titulo", ""), titular=d["titular"],
                empresa=d.get("empresa") if d["titular"] == "empresa" else None,
                pessoa=d.get("pessoa") if d["titular"] == "pessoa" else None,
                empreendimento=emp if d["titular"] == "empreendimento" else None,
                observacao=d.get("observacao", ""), criado_por=request.user,
            )
            versao = fluxos.enviar_versao(doc, d["arquivo"], request.user, d.get("validade"))
            if emp is not None:
                VinculoDocumento.objects.create(documento=doc, empreendimento=emp, etapa=etapa)
        auditoria.registrar(request, "criacao", doc, f"Documento enviado: {doc} (v1, SHA-256 {versao.sha256[:12]}…)",
                            empreendimento=emp, depois=auditoria.foto(doc))
        return Response(DocumentoDetalheSerializer(self.get_queryset().get(pk=doc.pk), context=self.get_serializer_context()).data, status=status.HTTP_201_CREATED)

    def _exigir_escrita(self, doc):
        if eh_interno(self.request.user):
            return
        emps = [v.empreendimento for v in doc.vinculos.all()]
        if not any(_pode(self.request.user, e) for e in emps):
            raise PermissionDenied("Seu perfil permite apenas consulta.")

    @action(detail=True, methods=["post"])
    def versoes(self, request, pk=None):
        doc = self.get_object()
        self._exigir_escrita(doc)
        validade = parse_date(request.data.get("validade") or "") if request.data.get("validade") else None
        versao = fluxos.enviar_versao(doc, request.FILES.get("arquivo"), request.user, validade)
        emp = doc.vinculos.first().empreendimento if doc.vinculos.exists() else None
        auditoria.registrar(request, "nova_versao", doc, f"Nova versão {versao.numero} de “{doc}” (anterior superada)",
                            empreendimento=emp)
        return Response(DocumentoDetalheSerializer(self.get_queryset().get(pk=doc.pk), context=self.get_serializer_context()).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def vincular(self, request, pk=None):
        doc = self.get_object() if eh_interno(request.user) else get_object_or_404(Documento, pk=pk)
        emp = obter_empreendimento(request.user, request.data.get("empreendimento"))
        exigir_interno(request.user, "Somente a equipe vincula documentos existentes.")
        etapa = None
        if request.data.get("etapa"):
            etapa = get_object_or_404(EtapaEmpreendimento, pk=request.data["etapa"], empreendimento=emp)
        vinculo, criado = VinculoDocumento.objects.get_or_create(documento=doc, empreendimento=emp, defaults={"etapa": etapa})
        if not criado and etapa and vinculo.etapa_id != etapa.id:
            vinculo.etapa = etapa
            vinculo.save(update_fields=["etapa"])
        auditoria.registrar(request, "vinculo", doc, f"Documento “{doc}” vinculado ao empreendimento" + (f" (etapa {etapa.codigo})" if etapa else ""), empreendimento=emp)
        return Response({"id": vinculo.id, "criado": criado})


def _pode(usuario, emp):
    from .acesso import pode_registrar
    return pode_registrar(usuario, emp)


def _versao_visivel(usuario, pk) -> VersaoDocumento:
    qs = VersaoDocumento.objects.select_related("documento")
    if not eh_interno(usuario):
        qs = qs.filter(documento__vinculos__empreendimento__in=empreendimentos_visiveis(usuario))
    versao = qs.filter(pk=pk).first()
    if versao is None:
        raise Http404
    return versao


@api_view(["POST"])
def versao_situacao(request, pk):
    versao = _versao_visivel(request.user, pk)
    doc = versao.documento
    emps = [v.empreendimento for v in doc.vinculos.select_related("empreendimento")]
    if not eh_interno(request.user) and not any(_pode(request.user, e) for e in emps):
        raise PermissionDenied("Seu perfil permite apenas consulta.")
    dados = dict(request.data.items())
    if dados.get("orgao"):
        dados["orgao"] = get_object_or_404(Orgao, pk=dados["orgao"])
    if dados.get("data_ato"):
        dados["data_ato"] = _data(dados["data_ato"], "data_ato")
    situacao = fluxos.registrar_situacao_documento(versao, request.user, dados)
    for emp in emps or [None]:
        auditoria.registrar(request, "situacao", doc, f"Documento “{doc}” v{versao.numero}: {situacao.get_situacao_display()}"
                            + (f" — {situacao.motivo}" if situacao.motivo else ""), empreendimento=emp)
    return Response(SituacaoDocumentoSerializer(situacao).data, status=status.HTTP_201_CREATED)


def _registrar_download(request, objeto, descricao, empreendimento=None):
    auditoria.registrar(request, "download", objeto, descricao, empreendimento=empreendimento)


@api_view(["GET"])
def versao_download(request, pk):
    versao = _versao_visivel(request.user, pk)
    vinculo = versao.documento.vinculos.first()
    _registrar_download(request, versao.documento, f"Download de “{versao.documento}” v{versao.numero}",
                        vinculo.empreendimento if vinculo else None)
    return resposta_download(versao.arquivo, versao.nome_original)


# ---------------------------------------------------------------------------
# Pendências
# ---------------------------------------------------------------------------
class PendenciaViewSet(viewsets.ModelViewSet):
    serializer_class = PendenciaSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["situacao", "impeditiva", "prioridade", "origem", "etapa", "reuniao"]
    search_fields = ["titulo", "descricao", "fundamento", "proxima_providencia"]
    ordering_fields = ["prazo", "criado_em", "prioridade"]

    def get_queryset(self):
        qs = Pendencia.objects.filter(empreendimento__in=empreendimentos_visiveis(self.request.user)).select_related(
            "empreendimento", "etapa", "responsavel_usuario", "responsavel_pessoa", "responsavel_orgao", "criado_por", "concluida_por",
        ).prefetch_related("evidencias__registrada_por", "evidencias__versao_documento__documento")
        qs = _filtrar_empreendimento(self.request, qs)
        if self.request.query_params.get("abertas") == "1":
            qs = qs.filter(situacao__in=Pendencia.ABERTAS)
        chave = self.request.query_params.get("responsavel")
        if chave:
            qs = _filtro_responsavel(qs, chave)
        return qs

    def perform_create(self, serializer):
        emp = serializer.validated_data["empreendimento"]
        if not empreendimentos_visiveis(self.request.user).filter(pk=emp.pk).exists():
            raise Http404
        exigir_registro(self.request.user, emp)
        p = serializer.save(criado_por=self.request.user)
        auditoria.registrar(self.request, "criacao", p, f"Pendência criada: {p.titulo}" + (" (impeditiva)" if p.impeditiva else ""), depois=auditoria.foto(p))

    def perform_update(self, serializer):
        exigir_registro(self.request.user, serializer.instance.empreendimento)
        if not serializer.instance.aberta:
            raise ValidationError({"situacao": "Pendência encerrada não é editada; reabra com motivo se necessário."})
        if "empreendimento" in serializer.validated_data and serializer.validated_data["empreendimento"] != serializer.instance.empreendimento:
            raise ValidationError({"empreendimento": "A pendência não muda de empreendimento."})
        antes = auditoria.foto(serializer.instance)
        p = serializer.save()
        auditoria.registrar(self.request, "alteracao", p, f"Pendência alterada: {p.titulo}", antes=antes, depois=auditoria.foto(p))

    def _resposta(self, p):
        return Response(PendenciaSerializer(self.get_queryset().get(pk=p.pk)).data)

    @action(detail=True, methods=["post"])
    def situacao(self, request, pk=None):
        p = self.get_object()
        exigir_registro(request.user, p.empreendimento)
        nova = request.data.get("situacao")
        if nova not in (Pendencia.Situacao.ABERTA, Pendencia.Situacao.EM_ANDAMENTO, Pendencia.Situacao.AGUARDANDO):
            raise ValidationError({"situacao": "Use concluir, cancelar ou reabrir para encerrar ou reabrir."})
        if not p.aberta:
            raise ValidationError({"situacao": "A pendência está encerrada."})
        antes = p.get_situacao_display()
        p.situacao = nova
        p.save()
        auditoria.registrar(request, "situacao", p, f"Pendência “{p.titulo}”: {antes} → {p.get_situacao_display()}")
        return self._resposta(p)

    @action(detail=True, methods=["post"])
    def evidencias(self, request, pk=None):
        p = self.get_object()
        exigir_registro(request.user, p.empreendimento)
        versao = None
        if request.data.get("versao_documento"):
            versao = _versao_visivel(request.user, request.data["versao_documento"])
        ev = fluxos.adicionar_evidencia(p, request.user, request.data.get("descricao", ""), request.FILES.get("arquivo"), versao)
        auditoria.registrar(request, "evidencia", p, f"Evidência registrada na pendência “{p.titulo}”"
                            + (f" (arquivo SHA-256 {ev.sha256[:12]}…)" if ev.sha256 else ""))
        return self._resposta(p)

    @action(detail=True, methods=["post"])
    def concluir(self, request, pk=None):
        p = self.get_object()
        exigir_registro(request.user, p.empreendimento)
        antes = auditoria.foto(p)
        fluxos.concluir_pendencia(p, request.user, request.data.get("como_atendida", ""))
        auditoria.registrar(request, "conclusao", p, f"Pendência concluída: {p.titulo}", antes=antes, depois=auditoria.foto(p))
        return self._resposta(p)

    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None):
        p = self.get_object()
        antes = auditoria.foto(p)
        fluxos.cancelar_pendencia(p, request.user, request.data.get("motivo", ""))
        auditoria.registrar(request, "cancelamento", p, f"Pendência cancelada: {p.titulo} — {p.motivo}", antes=antes, depois=auditoria.foto(p))
        return self._resposta(p)

    @action(detail=True, methods=["post"])
    def reabrir(self, request, pk=None):
        p = self.get_object()
        antes = auditoria.foto(p)
        fluxos.reabrir_pendencia(p, request.user, request.data.get("motivo", ""))
        auditoria.registrar(request, "reabertura", p, f"Pendência reaberta: {p.titulo} — {p.motivo}", antes=antes, depois=auditoria.foto(p))
        return self._resposta(p)


def _filtro_responsavel(qs, chave: str):
    if chave == "sem":
        return qs.filter(responsavel_usuario__isnull=True, responsavel_pessoa__isnull=True, responsavel_orgao__isnull=True)
    tipo, _, ident = chave.partition(":")
    campo = {"usuario": "responsavel_usuario_id", "pessoa": "responsavel_pessoa_id", "orgao": "responsavel_orgao_id"}.get(tipo)
    if not campo or not ident.isdigit():
        raise ValidationError({"responsavel": "Responsável inválido."})
    return qs.filter(**{campo: int(ident)})


@api_view(["GET"])
def evidencia_download(request, pk):
    ev = get_object_or_404(Evidencia.objects.select_related("pendencia__empreendimento"), pk=pk,
                           pendencia__empreendimento__in=empreendimentos_visiveis(request.user))
    _registrar_download(request, ev.pendencia, f"Download de evidência da pendência “{ev.pendencia.titulo}”", ev.pendencia.empreendimento)
    return resposta_download(ev.arquivo, ev.nome_original)


# ---------------------------------------------------------------------------
# Protocolos, exigências e decisões (cap. 7)
# ---------------------------------------------------------------------------
class ProtocoloViewSet(viewsets.ModelViewSet):
    serializer_class = ProtocoloSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["situacao", "orgao", "etapa"]
    search_fields = ["numero", "assunto"]

    def get_queryset(self):
        qs = Protocolo.objects.filter(empreendimento__in=empreendimentos_visiveis(self.request.user)).select_related(
            "orgao", "etapa", "empreendimento"
        ).prefetch_related("exigencias__respostas__registrada_por", "exigencias__pendencia", "decisoes__orgao",
                           "decisoes__registrada_por", "documentos__documento")
        return _filtrar_empreendimento(self.request, qs)

    def create(self, request, *args, **kwargs):
        emp = obter_empreendimento(request.user, request.data.get("empreendimento"))
        exigir_registro(request.user, emp)
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        etapa = ser.validated_data.get("etapa")
        if etapa and etapa.empreendimento_id != emp.id:
            raise ValidationError({"etapa": "A etapa não pertence ao empreendimento."})
        with transaction.atomic():
            protocolo = ser.save(empreendimento=emp, criado_por=request.user)
            if etapa and etapa.situacao == EtapaEmpreendimento.Situacao.NAO_INICIADA:
                etapa.situacao = EtapaEmpreendimento.Situacao.EM_ANDAMENTO
                etapa.save(update_fields=["situacao", "atualizado_em"])
        auditoria.registrar(request, "criacao", protocolo, f"Protocolo registrado: {protocolo.orgao} nº {protocolo.numero} — {protocolo.assunto}",
                            depois=auditoria.foto(protocolo))
        return Response(self.get_serializer(self.get_queryset().get(pk=protocolo.pk)).data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        exigir_registro(self.request.user, serializer.instance.empreendimento)
        antes = auditoria.foto(serializer.instance)
        p = serializer.save()
        auditoria.registrar(self.request, "alteracao", p, f"Protocolo alterado: {p}", antes=antes, depois=auditoria.foto(p))

    @action(detail=True, methods=["post"])
    def exigencias(self, request, pk=None):
        protocolo = self.get_object()
        exigir_registro_ou_orgao(request.user, protocolo)
        if protocolo.situacao in (Protocolo.Situacao.DEFERIDO, Protocolo.Situacao.INDEFERIDO):
            raise ValidationError({"situacao": "Protocolo já decidido."})
        descricao = (request.data.get("descricao") or "").strip()
        if not descricao:
            raise ValidationError({"descricao": "Descreva a exigência."})
        dados = {
            "descricao": descricao,
            "recebida_em": _data(request.data.get("recebida_em"), "recebida_em"),
            "prazo_resposta": parse_date(request.data.get("prazo_resposta") or "") or None,
            "proxima_providencia": request.data.get("proxima_providencia", ""),
        }
        if request.data.get("responsavel_usuario"):
            from contas.models import Usuario
            dados["responsavel_usuario"] = get_object_or_404(Usuario, pk=request.data["responsavel_usuario"], is_active=True)
        if request.data.get("responsavel_pessoa"):
            dados["responsavel_pessoa"] = get_object_or_404(Pessoa, pk=request.data["responsavel_pessoa"])
        exigencia = fluxos.registrar_exigencia(protocolo, request.user, dados)
        auditoria.registrar(request, "exigencia", protocolo,
                            f"Exigência recebida de {protocolo.orgao} (protocolo {protocolo.numero}); pendência impeditiva criada")
        return Response(ExigenciaSerializer(exigencia).data, status=status.HTTP_201_CREATED)


def _exigencia_visivel(usuario, pk) -> Exigencia:
    return get_object_or_404(
        Exigencia.objects.select_related("protocolo__empreendimento", "protocolo__orgao", "pendencia"),
        pk=pk, protocolo__empreendimento__in=empreendimentos_visiveis(usuario),
    )


@api_view(["POST"])
def exigencia_resposta(request, pk):
    exigencia = _exigencia_visivel(request.user, pk)
    exigir_registro(request.user, exigencia.protocolo.empreendimento)
    descricao = (request.data.get("descricao") or "").strip()
    if not descricao:
        raise ValidationError({"descricao": "Descreva a resposta enviada."})
    resposta = fluxos.registrar_resposta(
        exigencia, request.user, descricao, _data(request.data.get("enviada_em"), "enviada_em"), request.FILES.get("comprovante")
    )
    auditoria.registrar(request, "resposta", exigencia.protocolo, f"Resposta à exigência registrada ({exigencia.protocolo.orgao})",
                        empreendimento=exigencia.protocolo.empreendimento)
    return Response({"id": resposta.id}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def exigencia_manifestacao(request, pk):
    exigencia = _exigencia_visivel(request.user, pk)
    exigir_registro_ou_orgao(request.user, exigencia.protocolo)
    atendida = str(request.data.get("atendida")).lower() in ("1", "true", "sim")
    fluxos.registrar_manifestacao(
        exigencia, request.user, atendida, request.data.get("manifestacao", "") or "",
        _data(request.data.get("data"), "data"), request.data.get("proxima_providencia", "") or "",
    )
    auditoria.registrar(request, "manifestacao", exigencia.protocolo,
                        f"{exigencia.protocolo.orgao}: exigência {'atendida' if atendida else 'NÃO atendida'}",
                        empreendimento=exigencia.protocolo.empreendimento)
    return Response(ExigenciaSerializer(exigencia).data)


@api_view(["GET"])
def resposta_comprovante(request, pk):
    r = get_object_or_404(Resposta.objects.select_related("exigencia__protocolo__empreendimento"), pk=pk,
                          exigencia__protocolo__empreendimento__in=empreendimentos_visiveis(request.user))
    _registrar_download(request, r.exigencia.protocolo, "Download de comprovante de resposta", r.exigencia.protocolo.empreendimento)
    return resposta_download(r.comprovante, r.nome_original)


class DecisaoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = DecisaoSerializer

    def get_queryset(self):
        qs = Decisao.objects.filter(empreendimento__in=empreendimentos_visiveis(self.request.user)).select_related(
            "orgao", "registrada_por", "etapa"
        )
        return _filtrar_empreendimento(self.request, qs)

    def create(self, request):
        emp = obter_empreendimento(request.user, request.data.get("empreendimento"))
        protocolo_alvo = Protocolo.objects.filter(pk=request.data.get("protocolo") or 0, empreendimento=emp).first()
        como_orgao = bool(protocolo_alvo and atua_como_orgao(request.user, protocolo_alvo))
        if not como_orgao:
            exigir_interno(request.user, "Decisões oficiais só são registradas pela equipe interna ou pelo próprio órgão.")
        ser = DecisaoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        for campo in ("protocolo", "etapa"):
            if d.get(campo) and d[campo].empreendimento_id != emp.id:
                raise ValidationError({campo: "Não pertence ao empreendimento."})
        dados = {k: d.get(k) for k in ("protocolo", "etapa", "orgao", "tipo", "data", "descricao")}
        if como_orgao and dados.get("orgao") != protocolo_alvo.orgao:
            raise ValidationError({"orgao": "O órgão da decisão deve ser o do protocolo."})
        decisao = fluxos.registrar_decisao(request.user, {**dados, "empreendimento": emp}, request.FILES.get("arquivo"),
                                           como_orgao=como_orgao)
        auditoria.registrar(request, "decisao", decisao, f"Decisão registrada: {decisao.get_tipo_display()} — {decisao.orgao} ({decisao.data:%d/%m/%Y})")
        return Response(DecisaoSerializer(decisao).data, status=status.HTTP_201_CREATED)

    @action(detail=True)
    def arquivo(self, request, pk=None):
        decisao = self.get_object()
        _registrar_download(request, decisao, f"Download da evidência da decisão {decisao.get_tipo_display()}", decisao.empreendimento)
        return resposta_download(decisao.arquivo, decisao.nome_original)


# ---------------------------------------------------------------------------
# Reuniões
# ---------------------------------------------------------------------------
class ReuniaoViewSet(viewsets.ModelViewSet):
    serializer_class = ReuniaoSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = Reuniao.objects.filter(empreendimento__in=empreendimentos_visiveis(self.request.user)).prefetch_related(
            "encaminhamentos__responsavel_usuario", "encaminhamentos__responsavel_pessoa", "encaminhamentos__responsavel_orgao"
        ).select_related("criado_por")
        return _filtrar_empreendimento(self.request, qs)

    def create(self, request, *args, **kwargs):
        emp = obter_empreendimento(request.user, request.data.get("empreendimento"))
        exigir_registro(request.user, emp)
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        reuniao = ser.save(empreendimento=emp, criado_por=request.user)
        auditoria.registrar(request, "criacao", reuniao, f"Reunião registrada: {reuniao.titulo}")
        return Response(self.get_serializer(reuniao).data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        exigir_registro(self.request.user, serializer.instance.empreendimento)
        antes = auditoria.foto(serializer.instance)
        r = serializer.save()
        auditoria.registrar(self.request, "alteracao", r, f"Ata da reunião alterada: {r.titulo}", antes=antes, depois=auditoria.foto(r))


# ---------------------------------------------------------------------------
# Visões consolidadas
# ---------------------------------------------------------------------------
def _carteira_filtrada(request):
    qs = empreendimentos_visiveis(request.user)
    p = request.query_params
    if p.get("situacao", "ativo") != "todos":
        qs = qs.filter(situacao=p.get("situacao", "ativo"))
    for campo in ("municipio", "empresa", "responsavel_interno"):
        if p.get(campo):
            qs = qs.filter(**{campo: p[campo]})
    return qs


@api_view(["GET"])
def painel(request):
    dados = relatorios.painel(_carteira_filtrada(request))
    fase = request.query_params.get("fase")
    if fase:
        dados["carteira"] = [c for c in dados["carteira"] if c["fase_atual"] == fase]
    if request.query_params.get("atraso") == "1":
        dados["carteira"] = [c for c in dados["carteira"] if c["atrasadas"] > 0]
    return Response(dados)


@api_view(["GET"])
def avisos(request):
    return Response(analise_mod.avisos(request.user, empreendimentos_visiveis(request.user)))


@api_view(["GET"])
def mesa_orgao(request):
    emp_id = request.query_params.get("empreendimento")
    return Response(
        dossie.mesa_analise_orgao(
            request.user,
            int(emp_id) if emp_id and str(emp_id).isdigit() else None,
        )
    )


@api_view(["GET"])
def analise(request):
    exigir_interno(request.user)
    return Response(analise_mod.analise(empreendimentos_visiveis(request.user)))


@api_view(["GET"])
def prazos(request):
    try:
        dias = max(1, min(int(request.query_params.get("dias", 30)), 365))
    except ValueError:
        dias = 30
    qs = empreendimentos_visiveis(request.user)
    if request.query_params.get("empreendimento"):
        qs = qs.filter(pk=obter_empreendimento(request.user, request.query_params["empreendimento"]).pk)
    return Response({"dias": dias, "itens": relatorios.prazos(qs, dias)})


@api_view(["GET"])
def responsaveis(request):
    qs = empreendimentos_visiveis(request.user)
    if request.query_params.get("empreendimento"):
        qs = qs.filter(pk=obter_empreendimento(request.user, request.query_params["empreendimento"]).pk)
    return Response(relatorios.por_responsavel(qs))


@api_view(["GET"])
def whatsapp(request):
    chave = request.query_params.get("responsavel", "")
    qs = empreendimentos_visiveis(request.user)
    emp = None
    if request.query_params.get("empreendimento"):
        emp = obter_empreendimento(request.user, request.query_params["empreendimento"])
        qs = qs.filter(pk=emp.pk)
    grupo = next((g for g in relatorios.por_responsavel(qs) if g["chave"] == chave), None)
    if grupo is None:
        raise ValidationError({"responsavel": "Nenhuma pendência em aberto para este responsável."})
    texto = relatorios.texto_whatsapp(grupo)
    auditoria.registrar(request, "texto_gerado", None, f"Texto para WhatsApp gerado para {grupo['nome']}", empreendimento=emp, entidade="WhatsApp")
    telefone = "".join(ch for ch in (grupo.get("telefone") or "") if ch.isdigit())
    if telefone and not telefone.startswith("55"):
        telefone = "55" + telefone
    return Response({"texto": texto, "responsavel": grupo["nome"], "telefone": telefone})


@api_view(["GET", "POST"])
def indicadores(request):
    exigir_interno(request.user)
    if request.method == "POST":
        ser = MedicaoIndicadorSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        medicao = ser.save(registrada_por=request.user)
        auditoria.registrar(request, "criacao", medicao, f"Medição registrada: {medicao.get_indicador_display()} = {medicao.valor}")
        return Response(MedicaoIndicadorSerializer(medicao).data, status=status.HTTP_201_CREATED)
    return Response({
        "apurados": relatorios.indicadores_apurados(empreendimentos_visiveis(request.user)),
        "medicoes": MedicaoIndicadorSerializer(MedicaoIndicador.objects.select_related("registrada_por"), many=True).data,
    })


@api_view(["GET"])
def historico(request):
    exigir_interno(request.user)
    qs = Evento.objects.select_related("usuario", "empreendimento")
    p = request.query_params
    if p.get("empreendimento"):
        qs = qs.filter(empreendimento_id=p["empreendimento"])
    if p.get("acao"):
        qs = qs.filter(acao=p["acao"])
    if p.get("busca"):
        qs = qs.filter(Q(descricao__icontains=p["busca"]) | Q(usuario__nome__icontains=p["busca"]))
    return Response(EventoSerializer(qs[:500], many=True).data)


# ---------------------------------------------------------------------------
# Exportações CSV (RF-26)
# ---------------------------------------------------------------------------
def _csv(nome: str, cabecalho: list[str], linhas) -> HttpResponse:
    resposta = HttpResponse(content_type="text/csv; charset=utf-8")
    resposta["Content-Disposition"] = f'attachment; filename="{nome}"'
    resposta.write("﻿")  # BOM para o Excel reconhecer UTF-8
    escritor = csv.writer(resposta, delimiter=";")
    escritor.writerow(cabecalho)
    for linha in linhas:
        escritor.writerow(linha)
    return resposta


@api_view(["GET"])
def exportar_csv(request, tipo):
    visiveis = empreendimentos_visiveis(request.user)
    if tipo == "carteira":
        dados = relatorios.painel(visiveis)["carteira"]
        resp = _csv("carteira.csv", ["Empreendimento", "Empresa", "Município", "Modalidade", "Fase atual", "Progresso (%)",
                                     "Pendências abertas", "Impeditivas", "Atrasadas", "Responsável interno"],
                    ([c["nome"], c["empresa"], f"{c['municipio']}/{c['uf']}", c["modalidade"], c["fase_atual_nome"],
                      c["progresso"]["percentual"], c["pendencias_abertas"], c["impeditivas"], c["atrasadas"],
                      c["responsavel_interno"] or ""] for c in dados))
    elif tipo == "pendencias":
        qs = Pendencia.objects.filter(empreendimento__in=visiveis).select_related(
            "empreendimento", "etapa", "responsavel_usuario", "responsavel_pessoa", "responsavel_orgao")
        resp = _csv("pendencias.csv", ["Empreendimento", "Pendência", "Origem", "Fundamento", "Responsável", "Prazo",
                                       "Prioridade", "Impeditiva", "Situação", "Próxima providência", "Etapa"],
                    ([p.empreendimento.nome, p.titulo, p.get_origem_display(), p.fundamento, p.responsavel_nome or "SEM RESPONSÁVEL",
                      p.prazo.strftime("%d/%m/%Y") if p.prazo else "", p.get_prioridade_display(), "sim" if p.impeditiva else "não",
                      p.get_situacao_display(), p.proxima_providencia, p.etapa.codigo if p.etapa else ""] for p in qs))
    elif tipo == "documentos":
        vinculos = VinculoDocumento.objects.filter(empreendimento__in=visiveis).select_related(
            "empreendimento", "documento__tipo", "etapa").prefetch_related(
            Prefetch("documento__versoes", queryset=VersaoDocumento.objects.prefetch_related("situacoes").order_by("-numero")))
        def linhas():
            for v in vinculos:
                for ver in v.documento.versoes.all():
                    sit = list(ver.situacoes.all())
                    sit.sort(key=lambda s: (s.registrado_em, s.id), reverse=True)
                    yield [v.empreendimento.nome, str(v.documento), v.documento.tipo.nome, v.etapa.codigo if v.etapa else "",
                           ver.numero, ver.nome_original, ver.sha256, ver.validade.strftime("%d/%m/%Y") if ver.validade else "",
                           sit[0].get_situacao_display() if sit else "", timezone.localtime(ver.enviado_em).strftime("%d/%m/%Y %H:%M")]
        resp = _csv("documentos.csv", ["Empreendimento", "Documento", "Tipo", "Etapa", "Versão", "Arquivo", "SHA-256",
                                       "Validade", "Situação", "Enviado em"], linhas())
    else:
        raise Http404
    auditoria.registrar(request, "exportacao", None, f"Exportação CSV: {tipo}", entidade="exportação")
    return resp


# ---------------------------------------------------------------------------
# Acessos por empreendimento (administrador)
# ---------------------------------------------------------------------------
class AcessoViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [SomenteAdministrador]
    serializer_class = AcessoEmpreendimentoSerializer
    filterset_fields = ["usuario", "empreendimento"]

    def get_queryset(self):
        return AcessoEmpreendimento.objects.select_related("usuario", "empreendimento")

    def perform_create(self, serializer):
        usuario = serializer.validated_data["usuario"]
        if usuario.interno:
            raise ValidationError({"usuario": "Administradores e equipe interna já veem toda a carteira."})
        emp = serializer.validated_data["empreendimento"]
        if AcessoEmpreendimento.objects.filter(usuario=usuario, empreendimento=emp, revogado_em__isnull=True).exists():
            raise ValidationError({"empreendimento": "Este usuário já tem acesso ativo ao empreendimento."})
        pode = serializer.validated_data.get("pode_registrar", False) and usuario.papel == "profissional"
        acesso = serializer.save(concedido_por=self.request.user, pode_registrar=pode)
        auditoria.registrar(self.request, "acesso", acesso, f"Acesso concedido a {usuario.nome}" + (" (com registro)" if pode else " (consulta)"),
                            empreendimento=emp)

    @action(detail=True, methods=["post"])
    def revogar(self, request, pk=None):
        acesso = self.get_object()
        if acesso.revogado_em:
            raise ValidationError({"revogado_em": "Acesso já revogado."})
        acesso.revogado_em = timezone.now()
        acesso.revogado_por = request.user
        acesso.save()
        auditoria.registrar(request, "acesso", acesso, f"Acesso revogado de {acesso.usuario.nome}", empreendimento=acesso.empreendimento)
        return Response(AcessoEmpreendimentoSerializer(acesso).data)
