from rest_framework import serializers

from . import jornada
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
    Reuniao,
    Resposta,
    SituacaoDocumento,
    TipoDocumento,
    VersaoDocumento,
    VinculoDocumento,
    VinculoSocietario,
)
from .validadores import cnpj_valido, cpf_valido, so_digitos


class ResumoUsuarioSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField()


# ---------------------------------------------------------------------------
# Cadastros de apoio
# ---------------------------------------------------------------------------
class OrgaoSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)

    class Meta:
        model = Orgao
        fields = ["id", "nome", "tipo", "tipo_label", "uf", "contato"]


class ModalidadeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Modalidade
        fields = ["id", "nome", "descricao", "classificacao", "financiamento_caixa"]


class TipoDocumentoSerializer(serializers.ModelSerializer):
    fase_label = serializers.CharField(source="get_fase_display", read_only=True)
    classificacao_label = serializers.CharField(source="get_classificacao_display", read_only=True)

    class Meta:
        model = TipoDocumento
        fields = ["id", "nome", "titular", "fase", "fase_label", "classificacao", "classificacao_label", "fonte"]


# ---------------------------------------------------------------------------
# Empresas e pessoas
# ---------------------------------------------------------------------------
class EmpresaSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)
    total_empreendimentos = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Empresa
        fields = [
            "id", "razao_social", "nome_fantasia", "cnpj", "tipo", "tipo_label", "municipio", "uf",
            "email", "telefone", "observacoes", "criado_em", "total_empreendimentos",
        ]

    def validate_cnpj(self, valor):
        valor = so_digitos(valor)
        if not valor:
            return None
        if not cnpj_valido(valor):
            raise serializers.ValidationError("CNPJ inválido.")
        return valor


class PessoaSerializer(serializers.ModelSerializer):
    atuacao_label = serializers.CharField(source="get_atuacao_display", read_only=True)

    class Meta:
        model = Pessoa
        fields = [
            "id", "nome", "cpf", "email", "telefone", "municipio", "atuacao", "atuacao_label",
            "registro_profissional", "criado_em",
        ]

    def validate_cpf(self, valor):
        valor = so_digitos(valor)
        if not valor:
            return None
        if not cpf_valido(valor):
            raise serializers.ValidationError("CPF inválido.")
        return valor


class VinculoSocietarioSerializer(serializers.ModelSerializer):
    socio_nome = serializers.SerializerMethodField()

    class Meta:
        model = VinculoSocietario
        fields = ["id", "empresa", "socio_pessoa", "socio_empresa", "socio_nome", "qualificacao", "percentual"]

    def get_socio_nome(self, obj):
        return str(obj.socio_pessoa or obj.socio_empresa)

    def validate(self, dados):
        if bool(dados.get("socio_pessoa")) == bool(dados.get("socio_empresa")):
            raise serializers.ValidationError("Informe uma pessoa ou uma empresa sócia (apenas uma).")
        return dados


# ---------------------------------------------------------------------------
# Jornada
# ---------------------------------------------------------------------------
class EtapaModeloSerializer(serializers.ModelSerializer):
    depende_de = serializers.SlugRelatedField(many=True, read_only=True, slug_field="codigo")
    documentos_esperados = serializers.StringRelatedField(many=True, read_only=True)
    fase_label = serializers.CharField(source="get_fase_display", read_only=True)
    condicao_label = serializers.CharField(source="get_condicao_display", read_only=True)
    classificacao_label = serializers.CharField(source="get_classificacao_display", read_only=True)

    class Meta:
        model = EtapaModelo
        fields = [
            "id", "codigo", "nome", "fase", "fase_label", "ordem", "quem_age", "condicao", "condicao_label",
            "classificacao", "classificacao_label", "fonte", "depende_de", "documentos_esperados",
        ]


class ModeloJornadaSerializer(serializers.ModelSerializer):
    total_etapas = serializers.IntegerField(source="etapas.count", read_only=True)
    total_empreendimentos = serializers.IntegerField(source="empreendimentos.count", read_only=True)

    class Meta:
        model = ModeloJornada
        fields = ["id", "nome", "versao", "situacao", "descricao", "criado_em", "total_etapas", "total_empreendimentos"]


class RequisitoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    tipo_documento = serializers.IntegerField(source="tipo_documento_id")
    tipo_documento_nome = serializers.CharField(source="tipo_documento.nome")
    nao_se_aplica = serializers.BooleanField()
    motivo = serializers.CharField()
    atendido = serializers.SerializerMethodField()

    def get_atendido(self, obj):
        atendidos = self.context.get("tipos_atendidos", set())
        return obj.nao_se_aplica or obj.tipo_documento_id in atendidos


class EtapaEmpreendimentoSerializer(serializers.ModelSerializer):
    depende_de = serializers.SerializerMethodField()
    requisitos = serializers.SerializerMethodField()
    responsavel_nome = serializers.CharField(source="responsavel.nome", read_only=True, default=None)
    concluida_por_nome = serializers.CharField(source="concluida_por.nome", read_only=True, default=None)
    fase_label = serializers.CharField(source="get_fase_display", read_only=True)
    classificacao_label = serializers.CharField(source="get_classificacao_display", read_only=True)
    pendencias_abertas = serializers.SerializerMethodField()
    bloqueada = serializers.SerializerMethodField()

    class Meta:
        model = EtapaEmpreendimento
        fields = [
            "id", "codigo", "nome", "fase", "fase_label", "ordem", "quem_age", "classificacao", "classificacao_label",
            "fonte", "situacao", "justificativa", "responsavel", "responsavel_nome", "prazo", "evidencia_conclusao",
            "concluida_em", "concluida_por_nome", "revisar", "motivo_revisao", "depende_de", "requisitos",
            "pendencias_abertas", "bloqueada", "atualizado_em",
        ]
        read_only_fields = [
            "codigo", "situacao", "justificativa", "evidencia_conclusao", "concluida_em", "revisar", "motivo_revisao",
        ]

    def get_depende_de(self, obj):
        return [
            {"id": d.id, "codigo": d.codigo, "nome": d.nome, "situacao": d.situacao}
            for d in obj.depende_de.all()
        ]

    def get_requisitos(self, obj):
        return RequisitoSerializer(obj.requisitos.all(), many=True, context=self.context).data

    def get_pendencias_abertas(self, obj):
        return sum(1 for p in obj.pendencias.all() if p.aberta)

    def get_bloqueada(self, obj):
        return any(not d.resolvida for d in obj.depende_de.all())


class NovaEtapaSerializer(serializers.Serializer):
    codigo = serializers.CharField(max_length=10)
    nome = serializers.CharField(max_length=200)
    fase = serializers.ChoiceField(choices=EtapaEmpreendimento._meta.get_field("fase").choices)
    quem_age = serializers.CharField(max_length=200, required=False, allow_blank=True)
    depende_de = serializers.ListField(child=serializers.IntegerField(), required=False)


# ---------------------------------------------------------------------------
# Empreendimentos
# ---------------------------------------------------------------------------
class EmpreendimentoSerializer(serializers.ModelSerializer):
    empresa_nome = serializers.CharField(source="empresa.__str__", read_only=True)
    modalidade_nome = serializers.CharField(source="modalidade.nome", read_only=True)
    modelo_jornada_nome = serializers.CharField(source="modelo_jornada.__str__", read_only=True)
    responsavel_interno_nome = serializers.CharField(source="responsavel_interno.nome", read_only=True, default=None)
    situacao_label = serializers.CharField(source="get_situacao_display", read_only=True)
    pode_registrar = serializers.SerializerMethodField()

    class Meta:
        model = Empreendimento
        fields = [
            "id", "nome", "empresa", "empresa_nome", "modalidade", "modalidade_nome", "modelo_jornada",
            "modelo_jornada_nome", "municipio", "uf", "endereco", "responsavel_interno", "responsavel_interno_nome",
            "situacao", "situacao_label", "terreno_proprio", "possui_spe", "patrimonio_afetacao",
            "financiamento_caixa", "terreno_a_regularizar", "usa_bim", "latitude", "longitude", "vgv_estimado",
            "unidades_previstas", "descricao", "criado_em", "pode_registrar",
        ]
        read_only_fields = ["criado_em"]

    def get_pode_registrar(self, obj):
        from .acesso import pode_registrar

        request = self.context.get("request")
        return pode_registrar(request.user, obj) if request else False

    def validate_modelo_jornada(self, modelo):
        if self.instance is None and modelo.situacao != ModeloJornada.Situacao.ATIVO:
            raise serializers.ValidationError("Escolha um modelo de jornada ativo.")
        if self.instance is not None and modelo != self.instance.modelo_jornada:
            raise serializers.ValidationError("O modelo de jornada não muda depois de aplicado.")
        return modelo


class ParticipacaoSerializer(serializers.ModelSerializer):
    papel_label = serializers.CharField(source="get_papel_display", read_only=True)
    nome = serializers.SerializerMethodField()
    contato = serializers.SerializerMethodField()

    class Meta:
        model = Participacao
        fields = ["id", "empreendimento", "papel", "papel_label", "empresa", "pessoa", "nome", "contato", "observacao"]
        read_only_fields = ["empreendimento"]

    def get_nome(self, obj):
        return str(obj.empresa or obj.pessoa)

    def get_contato(self, obj):
        alvo = obj.empresa or obj.pessoa
        return {"email": alvo.email, "telefone": alvo.telefone}

    def validate(self, dados):
        if bool(dados.get("empresa")) == bool(dados.get("pessoa")):
            raise serializers.ValidationError("Informe uma empresa ou uma pessoa (apenas uma).")
        return dados


# ---------------------------------------------------------------------------
# Documentos
# ---------------------------------------------------------------------------
class SituacaoDocumentoSerializer(serializers.ModelSerializer):
    situacao_label = serializers.CharField(source="get_situacao_display", read_only=True)
    orgao_nome = serializers.CharField(source="orgao.nome", read_only=True, default=None)
    registrado_por_nome = serializers.CharField(source="registrado_por.nome", read_only=True, default=None)

    class Meta:
        model = SituacaoDocumento
        fields = [
            "id", "situacao", "situacao_label", "motivo", "orgao", "orgao_nome", "data_ato", "evidencia",
            "registrado_por_nome", "registrado_em",
        ]


class VersaoDocumentoSerializer(serializers.ModelSerializer):
    situacoes = SituacaoDocumentoSerializer(many=True, read_only=True)
    situacao_atual = serializers.SerializerMethodField()
    enviado_por_nome = serializers.CharField(source="enviado_por.nome", read_only=True)
    formato = serializers.SerializerMethodField()
    estado_cde = serializers.SerializerMethodField()
    bim_info = serializers.SerializerMethodField()

    class Meta:
        model = VersaoDocumento
        fields = [
            "id", "numero", "nome_original", "tamanho", "sha256", "validade", "enviado_por_nome", "enviado_em",
            "situacao_atual", "situacoes", "formato", "estado_cde", "bim_info",
        ]

    def get_formato(self, obj):
        ext = obj.nome_original.rsplit(".", 1)[-1].lower() if "." in obj.nome_original else ""
        return {"ifc": "bim", "dwg": "cad", "pdf": "pdf", "xlsx": "planilha", "xls": "planilha", "csv": "planilha"}.get(
            ext, "imagem" if ext in ("png", "jpg", "jpeg", "webp") else "outro")

    def get_situacao_atual(self, obj):
        lista = list(obj.situacoes.all())
        return lista[0].situacao if lista else None

    def get_estado_cde(self, obj):
        from .bim import estado_cde
        return estado_cde(self.get_situacao_atual(obj))

    def get_bim_info(self, obj):
        from .bim import inspecionar_versao_ifc
        return inspecionar_versao_ifc(obj)


class DocumentoSerializer(serializers.ModelSerializer):
    tipo_nome = serializers.CharField(source="tipo.nome", read_only=True)
    titular_nome = serializers.SerializerMethodField()
    versao_atual = serializers.SerializerMethodField()
    total_versoes = serializers.SerializerMethodField()
    vinculos = serializers.SerializerMethodField()

    class Meta:
        model = Documento
        fields = [
            "id", "tipo", "tipo_nome", "titulo", "titular", "empresa", "pessoa", "empreendimento", "titular_nome",
            "observacao", "criado_em", "versao_atual", "total_versoes", "vinculos",
        ]

    def get_titular_nome(self, obj):
        return str(obj.empresa or obj.pessoa or obj.empreendimento or "")

    def _versoes(self, obj):
        return sorted(obj.versoes.all(), key=lambda v: -v.numero)

    def get_versao_atual(self, obj):
        versoes = self._versoes(obj)
        return VersaoDocumentoSerializer(versoes[0]).data if versoes else None

    def get_total_versoes(self, obj):
        return len(self._versoes(obj))

    def get_vinculos(self, obj):
        visiveis = self.context.get("empreendimentos_visiveis")
        return [
            {"id": v.id, "empreendimento": v.empreendimento_id, "empreendimento_nome": v.empreendimento.nome,
             "etapa": v.etapa_id, "etapa_codigo": v.etapa.codigo if v.etapa_id else None}
            for v in obj.vinculos.all()
            if visiveis is None or v.empreendimento_id in visiveis
        ]


class DocumentoDetalheSerializer(DocumentoSerializer):
    versoes = serializers.SerializerMethodField()

    class Meta(DocumentoSerializer.Meta):
        fields = DocumentoSerializer.Meta.fields + ["versoes"]

    def get_versoes(self, obj):
        return VersaoDocumentoSerializer(self._versoes(obj), many=True).data


class NovoDocumentoSerializer(serializers.Serializer):
    tipo = serializers.PrimaryKeyRelatedField(queryset=TipoDocumento.objects.all())
    titulo = serializers.CharField(max_length=250, required=False, allow_blank=True)
    titular = serializers.ChoiceField(choices=Documento._meta.get_field("titular").choices)
    empresa = serializers.PrimaryKeyRelatedField(queryset=Empresa.objects.all(), required=False, allow_null=True)
    pessoa = serializers.PrimaryKeyRelatedField(queryset=Pessoa.objects.all(), required=False, allow_null=True)
    empreendimento = serializers.IntegerField(required=False, allow_null=True)
    etapa = serializers.IntegerField(required=False, allow_null=True)
    observacao = serializers.CharField(required=False, allow_blank=True)
    validade = serializers.DateField(required=False, allow_null=True)
    arquivo = serializers.FileField()

    def validate(self, dados):
        titular = dados["titular"]
        if titular == "empresa" and not dados.get("empresa"):
            raise serializers.ValidationError({"empresa": "Informe a empresa titular."})
        if titular == "pessoa" and not dados.get("pessoa"):
            raise serializers.ValidationError({"pessoa": "Informe a pessoa titular."})
        if titular == "empreendimento" and not dados.get("empreendimento"):
            raise serializers.ValidationError({"empreendimento": "Informe o empreendimento titular."})
        return dados


class VinculoDocumentoSerializer(serializers.ModelSerializer):
    class Meta:
        model = VinculoDocumento
        fields = ["id", "documento", "empreendimento", "etapa"]


# ---------------------------------------------------------------------------
# Pendências
# ---------------------------------------------------------------------------
class EvidenciaSerializer(serializers.ModelSerializer):
    registrada_por_nome = serializers.CharField(source="registrada_por.nome", read_only=True)
    tem_arquivo = serializers.SerializerMethodField()
    versao_documento_info = serializers.SerializerMethodField()

    class Meta:
        model = Evidencia
        fields = [
            "id", "descricao", "nome_original", "sha256", "versao_documento", "versao_documento_info",
            "registrada_por_nome", "registrada_em", "tem_arquivo",
        ]

    def get_tem_arquivo(self, obj):
        return bool(obj.arquivo)

    def get_versao_documento_info(self, obj):
        v = obj.versao_documento
        return {"documento": v.documento_id, "numero": v.numero, "nome": str(v.documento)} if v else None


class PendenciaSerializer(serializers.ModelSerializer):
    origem_label = serializers.CharField(source="get_origem_display", read_only=True)
    situacao_label = serializers.CharField(source="get_situacao_display", read_only=True)
    prioridade_label = serializers.CharField(source="get_prioridade_display", read_only=True)
    responsavel_nome = serializers.CharField(read_only=True)
    responsavel_chave = serializers.CharField(read_only=True)
    atrasada = serializers.BooleanField(read_only=True)
    empreendimento_nome = serializers.CharField(source="empreendimento.nome", read_only=True)
    etapa_info = serializers.SerializerMethodField()
    evidencias = EvidenciaSerializer(many=True, read_only=True)
    criado_por_nome = serializers.CharField(source="criado_por.nome", read_only=True, default=None)
    concluida_por_nome = serializers.CharField(source="concluida_por.nome", read_only=True, default=None)

    class Meta:
        model = Pendencia
        fields = [
            "id", "empreendimento", "empreendimento_nome", "etapa", "etapa_info", "titulo", "descricao", "origem",
            "origem_label", "fundamento", "protocolo", "reuniao", "responsavel_usuario", "responsavel_pessoa",
            "responsavel_orgao", "responsavel_nome", "responsavel_chave", "prazo", "prioridade", "prioridade_label",
            "impeditiva", "proxima_providencia", "situacao", "situacao_label", "como_atendida", "motivo", "atrasada",
            "criado_por_nome", "criado_em", "atualizado_em", "concluida_em", "concluida_por_nome", "evidencias",
        ]
        read_only_fields = ["situacao", "como_atendida", "motivo", "concluida_em", "protocolo"]

    def get_etapa_info(self, obj):
        return {"id": obj.etapa_id, "codigo": obj.etapa.codigo, "nome": obj.etapa.nome} if obj.etapa_id else None

    def validate(self, dados):
        responsaveis = [dados.get(c) for c in ("responsavel_usuario", "responsavel_pessoa", "responsavel_orgao")]
        if sum(1 for r in responsaveis if r) > 1:
            raise serializers.ValidationError("Escolha apenas um responsável (equipe, participante ou órgão).")
        emp = dados.get("empreendimento") or (self.instance.empreendimento if self.instance else None)
        etapa = dados.get("etapa")
        if etapa and emp and etapa.empreendimento_id != emp.id:
            raise serializers.ValidationError({"etapa": "A etapa não pertence a este empreendimento."})
        reuniao = dados.get("reuniao")
        if reuniao and emp and reuniao.empreendimento_id != emp.id:
            raise serializers.ValidationError({"reuniao": "A reunião não pertence a este empreendimento."})
        return dados


# ---------------------------------------------------------------------------
# Protocolos, exigências, respostas e decisões
# ---------------------------------------------------------------------------
class RespostaSerializer(serializers.ModelSerializer):
    registrada_por_nome = serializers.CharField(source="registrada_por.nome", read_only=True)
    tem_comprovante = serializers.SerializerMethodField()

    class Meta:
        model = Resposta
        fields = ["id", "descricao", "enviada_em", "nome_original", "sha256", "registrada_por_nome", "registrada_em", "tem_comprovante"]

    def get_tem_comprovante(self, obj):
        return bool(obj.comprovante)


class ExigenciaSerializer(serializers.ModelSerializer):
    respostas = RespostaSerializer(many=True, read_only=True)
    situacao_label = serializers.CharField(source="get_situacao_display", read_only=True)
    pendencia_situacao = serializers.CharField(source="pendencia.situacao", read_only=True, default=None)

    class Meta:
        model = Exigencia
        fields = [
            "id", "protocolo", "descricao", "recebida_em", "prazo_resposta", "pendencia", "pendencia_situacao",
            "situacao", "situacao_label", "manifestacao", "manifestada_em", "respostas", "criado_em",
        ]


class DecisaoSerializer(serializers.ModelSerializer):
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)
    orgao_nome = serializers.CharField(source="orgao.nome", read_only=True)
    registrada_por_nome = serializers.CharField(source="registrada_por.nome", read_only=True)
    etapa_codigo = serializers.CharField(source="etapa.codigo", read_only=True, default=None)

    class Meta:
        model = Decisao
        fields = [
            "id", "empreendimento", "protocolo", "etapa", "etapa_codigo", "orgao", "orgao_nome", "tipo", "tipo_label",
            "data", "descricao", "nome_original", "sha256", "registrada_por_nome", "registrada_em",
        ]
        read_only_fields = ["nome_original", "sha256", "registrada_em"]


class ProtocoloSerializer(serializers.ModelSerializer):
    orgao_nome = serializers.CharField(source="orgao.nome", read_only=True)
    situacao_label = serializers.CharField(source="get_situacao_display", read_only=True)
    etapa_info = serializers.SerializerMethodField()
    exigencias = ExigenciaSerializer(many=True, read_only=True)
    decisoes = DecisaoSerializer(many=True, read_only=True)
    documentos_info = serializers.SerializerMethodField()
    pode_atuar_orgao = serializers.SerializerMethodField()
    comparativo_versoes = serializers.SerializerMethodField()
    dias_em_analise = serializers.SerializerMethodField()

    class Meta:
        model = Protocolo
        fields = [
            "id", "empreendimento", "etapa", "etapa_info", "orgao", "orgao_nome", "numero", "assunto",
            "data_protocolo", "previsao_resposta", "situacao", "situacao_label", "documentos", "documentos_info",
            "observacao", "criado_em", "exigencias", "decisoes", "pode_atuar_orgao", "comparativo_versoes", "dias_em_analise",
        ]
        read_only_fields = ["empreendimento", "situacao"]

    def get_pode_atuar_orgao(self, obj):
        from .acesso import atua_como_orgao

        request = self.context.get("request")
        return atua_como_orgao(request.user, obj) if request else False

    def get_etapa_info(self, obj):
        return {"id": obj.etapa_id, "codigo": obj.etapa.codigo, "nome": obj.etapa.nome} if obj.etapa_id else None

    def get_documentos_info(self, obj):
        return [
            {"id": v.id, "documento": v.documento_id, "nome": str(v.documento), "numero": v.numero}
            for v in obj.documentos.all()
        ]

    def get_comparativo_versoes(self, obj):
        from .dossie import comparativo_versoes_protocolo
        return comparativo_versoes_protocolo(obj)

    def get_dias_em_analise(self, obj):
        from django.utils import timezone
        return max(0, (timezone.localdate() - obj.data_protocolo).days) if obj.data_protocolo else 0


class ReuniaoSerializer(serializers.ModelSerializer):
    encaminhamentos = serializers.SerializerMethodField()
    criado_por_nome = serializers.CharField(source="criado_por.nome", read_only=True, default=None)

    class Meta:
        model = Reuniao
        fields = ["id", "empreendimento", "data", "titulo", "participantes", "ata", "criado_por_nome", "criado_em", "encaminhamentos"]
        read_only_fields = ["empreendimento"]

    def get_encaminhamentos(self, obj):
        return [
            {"id": p.id, "titulo": p.titulo, "situacao": p.situacao, "responsavel": p.responsavel_nome, "prazo": p.prazo}
            for p in obj.encaminhamentos.all()
        ]


# ---------------------------------------------------------------------------
# Controle
# ---------------------------------------------------------------------------
class EventoSerializer(serializers.ModelSerializer):
    usuario_nome = serializers.CharField(source="usuario.nome", read_only=True, default="Sistema")
    empreendimento_nome = serializers.CharField(source="empreendimento.nome", read_only=True, default=None)

    class Meta:
        model = Evento
        fields = [
            "id", "empreendimento", "empreendimento_nome", "usuario_nome", "acao", "entidade", "entidade_id",
            "descricao", "antes", "depois", "ip", "criado_em",
        ]


class MedicaoIndicadorSerializer(serializers.ModelSerializer):
    indicador_label = serializers.CharField(source="get_indicador_display", read_only=True)
    tipo_label = serializers.CharField(source="get_tipo_display", read_only=True)
    registrada_por_nome = serializers.CharField(source="registrada_por.nome", read_only=True)

    class Meta:
        model = MedicaoIndicador
        fields = [
            "id", "indicador", "indicador_label", "tipo", "tipo_label", "valor", "metodo", "data",
            "registrada_por_nome", "registrada_em",
        ]


class AcessoEmpreendimentoSerializer(serializers.ModelSerializer):
    empreendimento_nome = serializers.CharField(source="empreendimento.nome", read_only=True)
    usuario_nome = serializers.CharField(source="usuario.nome", read_only=True)
    ativo = serializers.SerializerMethodField()

    class Meta:
        model = AcessoEmpreendimento
        fields = [
            "id", "usuario", "usuario_nome", "empreendimento", "empreendimento_nome", "pode_registrar",
            "concedido_em", "revogado_em", "ativo",
        ]
        read_only_fields = ["concedido_em", "revogado_em"]

    def get_ativo(self, obj):
        return obj.revogado_em is None


def contexto_etapas(empreendimento) -> dict:
    return {"tipos_atendidos": jornada.tipos_atendidos(empreendimento)}
