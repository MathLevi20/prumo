"""
Modelo de dados do núcleo (seção 11.3 do Documento de Abertura).

O empreendimento é a unidade central. Empresas e pessoas são cadastradas uma vez e
participam de vários empreendimentos por meio da Participação.
"""
import uuid
from pathlib import Path

from django.conf import settings
from django.db import models
from django.utils import timezone

from .imutavel import ModeloImutavel

Usuario = settings.AUTH_USER_MODEL


# ---------------------------------------------------------------------------
# Vocabulários compartilhados
# ---------------------------------------------------------------------------
class Fase(models.TextChoices):
    TERRENO = "terreno", "Terreno e viabilidade"
    SOCIETARIA = "societaria", "Estrutura societária"
    HABILITACAO = "habilitacao", "Habilitação e GERIC"
    REGULARIZACAO = "regularizacao", "Regularização"
    PROJETOS = "projetos", "Projetos"
    LICENCIAMENTO = "licenciamento", "Licenciamento"
    REGISTRO = "registro", "Registro da incorporação"
    PROPOSTA = "proposta", "Proposta à CAIXA"
    ANALISES = "analises", "Análises"
    CONTRATACAO = "contratacao", "Contratação"
    OBRA = "obra", "Obra"
    COMERCIALIZACAO = "comercializacao", "Comercialização e repasses"
    CONCLUSAO = "conclusao", "Conclusão e entrega"


ORDEM_FASES = {valor: indice for indice, valor in enumerate(Fase.values)}


class Classificacao(models.TextChoices):
    """Natureza da fonte de cada regra (seção 13.2)."""

    NORMA = "norma", "Norma oficial"
    ORIENTACAO = "orientacao", "Orientação operacional"
    DIDATICO = "didatico", "Didático (curso)"
    METODO = "metodo", "Método da consultoria"
    CASO = "caso", "Caso particular"
    PENDENTE = "pendente", "Pendente de confirmação"
    PROPRIA = "propria", "Proposta própria"


class Titular(models.TextChoices):
    EMPRESA = "empresa", "Empresa"
    PESSOA = "pessoa", "Pessoa"
    EMPREENDIMENTO = "empreendimento", "Empreendimento"


def caminho_privado(instancia, nome_original: str) -> str:
    """Nome aleatório no disco; o nome original fica apenas no banco."""
    extensao = Path(nome_original).suffix.lower()[:10]
    agora = timezone.now()
    return f"{agora:%Y/%m}/{uuid.uuid4().hex}{extensao}"


# ---------------------------------------------------------------------------
# Cadastros de apoio
# ---------------------------------------------------------------------------
class Orgao(models.Model):
    class Tipo(models.TextChoices):
        CAIXA = "caixa", "CAIXA"
        PREFEITURA = "prefeitura", "Prefeitura"
        CARTORIO = "cartorio", "Cartório"
        AMBIENTAL = "ambiental", "Órgão ambiental"
        CONCESSIONARIA = "concessionaria", "Concessionária"
        BOMBEIROS = "bombeiros", "Corpo de Bombeiros"
        JUNTA = "junta", "Junta Comercial"
        RECEITA = "receita", "Receita Federal"
        OUTRO = "outro", "Outro"

    nome = models.CharField(max_length=200, unique=True)
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    uf = models.CharField(max_length=2, blank=True)
    contato = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "órgão"

    def __str__(self):
        return self.nome


class Modalidade(models.Model):
    nome = models.CharField(max_length=120, unique=True)
    descricao = models.TextField(blank=True)
    classificacao = models.CharField(max_length=20, choices=Classificacao.choices, default=Classificacao.ORIENTACAO)
    financiamento_caixa = models.BooleanField(
        default=False, help_text="Sugere marcar a característica 'financiamento à produção pela CAIXA'."
    )

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class TipoDocumento(models.Model):
    nome = models.CharField(max_length=200, unique=True)
    titular = models.CharField(max_length=20, choices=Titular.choices)
    fase = models.CharField(max_length=20, choices=Fase.choices)
    classificacao = models.CharField(max_length=20, choices=Classificacao.choices)
    fonte = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "tipo de documento"

    def __str__(self):
        return self.nome


# ---------------------------------------------------------------------------
# Empresas, pessoas e empreendimentos
# ---------------------------------------------------------------------------
class Empresa(models.Model):
    class Tipo(models.TextChoices):
        INCORPORADORA = "incorporadora", "Incorporadora"
        CONSTRUTORA = "construtora", "Construtora"
        INCORPORADORA_CONSTRUTORA = "incorp_constr", "Incorporadora e construtora"
        SPE = "spe", "SPE"
        PRESTADORA = "prestadora", "Prestadora de serviços"
        OUTRA = "outra", "Outra"

    razao_social = models.CharField(max_length=200)
    nome_fantasia = models.CharField(max_length=200, blank=True)
    cnpj = models.CharField(
        max_length=14, unique=True, null=True, blank=True, help_text="Somente dígitos. Em branco para SPE em constituição."
    )
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    municipio = models.CharField(max_length=120, blank=True)
    uf = models.CharField(max_length=2, blank=True)
    email = models.EmailField(blank=True)
    telefone = models.CharField(max_length=30, blank=True)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["razao_social"]

    def __str__(self):
        return self.nome_fantasia or self.razao_social


class Pessoa(models.Model):
    class Atuacao(models.TextChoices):
        SOCIO = "socio", "Sócio / administrador"
        ENGENHEIRO = "engenheiro", "Engenheiro(a)"
        ARQUITETO = "arquiteto", "Arquiteto(a)"
        CONTADOR = "contador", "Contador(a)"
        ADVOGADO = "advogado", "Advogado(a)"
        DESPACHANTE = "despachante", "Despachante"
        CORRETOR = "corretor", "Corretor(a)"
        PROPRIETARIO = "proprietario", "Proprietário(a) de terreno"
        CONTATO = "contato", "Contato"
        OUTRO = "outro", "Outro"

    nome = models.CharField(max_length=200)
    cpf = models.CharField(max_length=11, unique=True, null=True, blank=True, help_text="Somente dígitos.")
    email = models.EmailField(blank=True)
    telefone = models.CharField(max_length=30, blank=True)
    municipio = models.CharField(max_length=120, blank=True)
    atuacao = models.CharField(max_length=20, choices=Atuacao.choices, default=Atuacao.CONTATO)
    registro_profissional = models.CharField(max_length=60, blank=True, help_text="CREA, CAU, OAB, CRC…")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class VinculoSocietario(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name="socios")
    socio_pessoa = models.ForeignKey(Pessoa, null=True, blank=True, on_delete=models.PROTECT, related_name="sociedades")
    socio_empresa = models.ForeignKey(
        Empresa, null=True, blank=True, on_delete=models.PROTECT, related_name="participacoes_societarias"
    )
    qualificacao = models.CharField(max_length=120, default="Sócio")
    percentual = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                name="vinculo_um_socio",
                condition=(
                    models.Q(socio_pessoa__isnull=False, socio_empresa__isnull=True)
                    | models.Q(socio_pessoa__isnull=True, socio_empresa__isnull=False)
                ),
            )
        ]


class ModeloJornada(models.Model):
    class Situacao(models.TextChoices):
        RASCUNHO = "rascunho", "Rascunho"
        ATIVO = "ativo", "Ativo"
        ARQUIVADO = "arquivado", "Arquivado"

    nome = models.CharField(max_length=150)
    versao = models.PositiveIntegerField(default=1)
    situacao = models.CharField(max_length=20, choices=Situacao.choices, default=Situacao.RASCUNHO)
    descricao = models.TextField(blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome", "-versao"]
        unique_together = [("nome", "versao")]
        verbose_name = "modelo de jornada"

    def __str__(self):
        return f"{self.nome} · v{self.versao}"


class Empreendimento(models.Model):
    class Situacao(models.TextChoices):
        ATIVO = "ativo", "Ativo"
        PAUSADO = "pausado", "Pausado"
        ENCERRADO = "encerrado", "Encerrado"

    nome = models.CharField(max_length=200)
    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, related_name="empreendimentos")
    modalidade = models.ForeignKey(Modalidade, on_delete=models.PROTECT)
    modelo_jornada = models.ForeignKey(ModeloJornada, on_delete=models.PROTECT, related_name="empreendimentos")
    municipio = models.CharField(max_length=120, default="Teresina")
    uf = models.CharField(max_length=2, default="PI")
    endereco = models.CharField(max_length=300, blank=True)
    responsavel_interno = models.ForeignKey(
        Usuario, null=True, blank=True, on_delete=models.SET_NULL, related_name="empreendimentos_responsavel"
    )
    situacao = models.CharField(max_length=20, choices=Situacao.choices, default=Situacao.ATIVO)

    # Características: definem quais etapas "não se aplicam" (cap. 6)
    terreno_proprio = models.BooleanField(default=False)
    possui_spe = models.BooleanField(default=False)
    patrimonio_afetacao = models.BooleanField(default=False)
    financiamento_caixa = models.BooleanField(default=True)
    terreno_a_regularizar = models.BooleanField(default=False)
    usa_bim = models.BooleanField(
        "projetos em BIM", default=False, help_text="A plataforma funciona sem BIM: basta enviar PDF. Com BIM, aceita IFC."
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    vgv_estimado = models.DecimalField(
        "VGV (estimativa interna)", max_digits=14, decimal_places=2, null=True, blank=True
    )
    unidades_previstas = models.PositiveIntegerField(null=True, blank=True)
    descricao = models.TextField(blank=True)
    criado_por = models.ForeignKey(Usuario, null=True, on_delete=models.SET_NULL, related_name="+")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Participacao(models.Model):
    class Papel(models.TextChoices):
        INCORPORADORA = "incorporadora", "Incorporadora"
        CONSTRUTORA = "construtora", "Construtora"
        PROPONENTE = "proponente", "Proponente"
        SPE = "spe", "SPE"
        SOCIO = "socio", "Sócio"
        PROPRIETARIO_TERRENO = "proprietario", "Proprietário do terreno"
        RESPONSAVEL_TECNICO = "resp_tecnico", "Responsável técnico"
        ARQUITETO = "arquiteto", "Arquiteto"
        CONTADOR = "contador", "Contador"
        ADVOGADO = "advogado", "Advogado"
        DESPACHANTE = "despachante", "Despachante"
        CORRETOR = "corretor", "Corretor"
        OUTRO = "outro", "Outro"

    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.CASCADE, related_name="participacoes")
    papel = models.CharField(max_length=20, choices=Papel.choices)
    empresa = models.ForeignKey(Empresa, null=True, blank=True, on_delete=models.PROTECT, related_name="participacoes")
    pessoa = models.ForeignKey(Pessoa, null=True, blank=True, on_delete=models.PROTECT, related_name="participacoes")
    observacao = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "participação"
        constraints = [
            models.CheckConstraint(
                name="participacao_empresa_ou_pessoa",
                condition=(
                    models.Q(empresa__isnull=False, pessoa__isnull=True)
                    | models.Q(empresa__isnull=True, pessoa__isnull=False)
                ),
            )
        ]


class AcessoEmpreendimento(models.Model):
    """Acesso de profissionais restritos e clientes a um empreendimento autorizado."""

    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="acessos_empreendimento")
    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.CASCADE, related_name="acessos")
    pode_registrar = models.BooleanField(default=False)
    concedido_por = models.ForeignKey(Usuario, null=True, on_delete=models.SET_NULL, related_name="+")
    concedido_em = models.DateTimeField(auto_now_add=True)
    revogado_em = models.DateTimeField(null=True, blank=True)
    revogado_por = models.ForeignKey(Usuario, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-concedido_em"]


# ---------------------------------------------------------------------------
# Jornada
# ---------------------------------------------------------------------------
class Condicao(models.TextChoices):
    SEMPRE = "sempre", "Sempre"
    SE_SPE = "se_spe", "Se houver SPE"
    SE_TERRENO_TERCEIRO = "se_terreno_terceiro", "Se não houver terreno próprio"
    SE_FINANCIAMENTO = "se_financiamento", "Se houver financiamento CAIXA"
    SE_REGULARIZAR = "se_regularizar", "Se houver terreno a regularizar"
    SE_AFETACAO = "se_afetacao", "Se houver patrimônio de afetação"


class EtapaModelo(models.Model):
    modelo = models.ForeignKey(ModeloJornada, on_delete=models.CASCADE, related_name="etapas")
    codigo = models.CharField(max_length=10)
    nome = models.CharField(max_length=200)
    fase = models.CharField(max_length=20, choices=Fase.choices)
    ordem = models.PositiveIntegerField(default=0)
    quem_age = models.CharField(max_length=200, blank=True)
    condicao = models.CharField(max_length=30, choices=Condicao.choices, default=Condicao.SEMPRE)
    classificacao = models.CharField(max_length=20, choices=Classificacao.choices)
    fonte = models.TextField(blank=True)
    descricao = models.TextField(blank=True)
    depende_de = models.ManyToManyField("self", symmetrical=False, blank=True, related_name="dependentes")
    documentos_esperados = models.ManyToManyField(TipoDocumento, blank=True, related_name="etapas_modelo")

    class Meta:
        ordering = ["ordem"]
        unique_together = [("modelo", "codigo")]
        verbose_name = "etapa do modelo"

    def __str__(self):
        return f"{self.codigo} · {self.nome}"


class EtapaEmpreendimento(models.Model):
    class Situacao(models.TextChoices):
        NAO_INICIADA = "nao_iniciada", "Não iniciada"
        EM_ANDAMENTO = "em_andamento", "Em andamento"
        EM_EXIGENCIA = "em_exigencia", "Em exigência"
        CONCLUIDA = "concluida", "Concluída"
        NAO_SE_APLICA = "nao_se_aplica", "Não se aplica"

    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.CASCADE, related_name="etapas")
    etapa_modelo = models.ForeignKey(EtapaModelo, null=True, blank=True, on_delete=models.SET_NULL)
    codigo = models.CharField(max_length=10)
    nome = models.CharField(max_length=200)
    fase = models.CharField(max_length=20, choices=Fase.choices)
    ordem = models.PositiveIntegerField(default=0)
    quem_age = models.CharField(max_length=200, blank=True)
    classificacao = models.CharField(max_length=20, choices=Classificacao.choices)
    fonte = models.TextField(blank=True)
    depende_de = models.ManyToManyField("self", symmetrical=False, blank=True, related_name="dependentes")

    situacao = models.CharField(max_length=20, choices=Situacao.choices, default=Situacao.NAO_INICIADA)
    justificativa = models.TextField(blank=True, help_text="Obrigatória para 'não se aplica'.")
    responsavel = models.ForeignKey(Usuario, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    prazo = models.DateField(null=True, blank=True)
    evidencia_conclusao = models.TextField(blank=True)
    concluida_em = models.DateTimeField(null=True, blank=True)
    concluida_por = models.ForeignKey(Usuario, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    revisar = models.BooleanField(default=False, help_text="Marcada quando uma etapa de que depende foi reaberta.")
    motivo_revisao = models.TextField(blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["ordem"]
        unique_together = [("empreendimento", "codigo")]
        verbose_name = "etapa do empreendimento"

    def __str__(self):
        return f"{self.codigo} · {self.nome}"

    @property
    def resolvida(self) -> bool:
        return self.situacao in (self.Situacao.CONCLUIDA, self.Situacao.NAO_SE_APLICA)


class RequisitoDocumental(models.Model):
    etapa = models.ForeignKey(EtapaEmpreendimento, on_delete=models.CASCADE, related_name="requisitos")
    tipo_documento = models.ForeignKey(TipoDocumento, on_delete=models.PROTECT)
    nao_se_aplica = models.BooleanField(default=False)
    motivo = models.TextField(blank=True)

    class Meta:
        unique_together = [("etapa", "tipo_documento")]


# ---------------------------------------------------------------------------
# Documentos
# ---------------------------------------------------------------------------
class Documento(models.Model):
    """Cadastro único: um titular (empresa, pessoa ou empreendimento) e vários vínculos."""

    tipo = models.ForeignKey(TipoDocumento, on_delete=models.PROTECT, related_name="documentos")
    titulo = models.CharField(max_length=250, blank=True)
    titular = models.CharField(max_length=20, choices=Titular.choices)
    empresa = models.ForeignKey(Empresa, null=True, blank=True, on_delete=models.PROTECT, related_name="documentos")
    pessoa = models.ForeignKey(Pessoa, null=True, blank=True, on_delete=models.PROTECT, related_name="documentos")
    empreendimento = models.ForeignKey(
        Empreendimento, null=True, blank=True, on_delete=models.PROTECT, related_name="documentos_proprios"
    )
    observacao = models.TextField(blank=True)
    criado_por = models.ForeignKey(Usuario, null=True, on_delete=models.SET_NULL, related_name="+")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]

    def __str__(self):
        return self.titulo or self.tipo.nome


class VinculoDocumento(models.Model):
    documento = models.ForeignKey(Documento, on_delete=models.CASCADE, related_name="vinculos")
    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.CASCADE, related_name="vinculos_documento")
    etapa = models.ForeignKey(
        EtapaEmpreendimento, null=True, blank=True, on_delete=models.SET_NULL, related_name="vinculos_documento"
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("documento", "empreendimento")]


class VersaoDocumento(ModeloImutavel):
    """Cada envio cria uma versão nova com SHA-256; versões não podem ser alteradas nem apagadas."""

    documento = models.ForeignKey(Documento, on_delete=models.PROTECT, related_name="versoes")
    numero = models.PositiveIntegerField()
    arquivo = models.FileField(upload_to=caminho_privado, max_length=300)
    nome_original = models.CharField(max_length=255)
    tamanho = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    validade = models.DateField(null=True, blank=True)
    enviado_por = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    enviado_em = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-numero"]
        unique_together = [("documento", "numero")]
        verbose_name = "versão de documento"


class SituacaoDocumento(ModeloImutavel):
    class Situacao(models.TextChoices):
        RECEBIDO = "recebido", "Recebido"
        CONFERIDO = "conferido", "Conferido pela consultoria"
        DEVOLVIDO = "devolvido", "Devolvido para correção"
        PROTOCOLADO = "protocolado", "Protocolado"
        EM_EXIGENCIA = "em_exigencia", "Em exigência"
        APROVADO = "aprovado", "Aprovado pelo órgão"
        SUPERADO = "superado", "Superado"

    versao = models.ForeignKey(VersaoDocumento, on_delete=models.PROTECT, related_name="situacoes")
    situacao = models.CharField(max_length=20, choices=Situacao.choices)
    motivo = models.TextField(blank=True)
    orgao = models.ForeignKey(Orgao, null=True, blank=True, on_delete=models.PROTECT)
    data_ato = models.DateField(null=True, blank=True)
    evidencia = models.TextField(blank=True)
    registrado_por = models.ForeignKey(Usuario, null=True, on_delete=models.PROTECT, related_name="+")
    registrado_em = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-registrado_em", "-id"]
        verbose_name = "situação de documento"


SITUACOES_DOCUMENTO_VALIDAS = (
    SituacaoDocumento.Situacao.CONFERIDO,
    SituacaoDocumento.Situacao.PROTOCOLADO,
    SituacaoDocumento.Situacao.APROVADO,
)


# ---------------------------------------------------------------------------
# Acompanhamento: protocolos, exigências, decisões, reuniões e pendências
# ---------------------------------------------------------------------------
class Protocolo(models.Model):
    class Situacao(models.TextChoices):
        EM_ANALISE = "em_analise", "Em análise"
        EM_EXIGENCIA = "em_exigencia", "Em exigência"
        DEFERIDO = "deferido", "Deferido"
        INDEFERIDO = "indeferido", "Indeferido"

    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.CASCADE, related_name="protocolos")
    etapa = models.ForeignKey(EtapaEmpreendimento, null=True, blank=True, on_delete=models.SET_NULL, related_name="protocolos")
    orgao = models.ForeignKey(Orgao, on_delete=models.PROTECT)
    numero = models.CharField(max_length=100)
    assunto = models.CharField(max_length=250)
    data_protocolo = models.DateField()
    previsao_resposta = models.DateField(null=True, blank=True)
    situacao = models.CharField(max_length=20, choices=Situacao.choices, default=Situacao.EM_ANALISE)
    documentos = models.ManyToManyField(VersaoDocumento, blank=True, related_name="protocolos")
    observacao = models.TextField(blank=True)
    criado_por = models.ForeignKey(Usuario, null=True, on_delete=models.SET_NULL, related_name="+")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data_protocolo", "-id"]

    def __str__(self):
        return f"{self.orgao} nº {self.numero}"


class Reuniao(models.Model):
    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.CASCADE, related_name="reunioes")
    data = models.DateTimeField()
    titulo = models.CharField(max_length=200)
    participantes = models.TextField(blank=True)
    ata = models.TextField(blank=True)
    criado_por = models.ForeignKey(Usuario, null=True, on_delete=models.SET_NULL, related_name="+")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data"]
        verbose_name = "reunião"


class Pendencia(models.Model):
    """A pendência é a unidade de cobrança da plataforma (cap. 9)."""

    class Origem(models.TextChoices):
        EXIGENCIA_ORGAO = "exigencia", "Exigência de órgão"
        CAIXA = "caixa", "CAIXA"
        PREFEITURA = "prefeitura", "Prefeitura"
        CARTORIO = "cartorio", "Cartório"
        CONSULTORIA = "consultoria", "Consultoria"
        REUNIAO = "reuniao", "Reunião"
        CLIENTE = "cliente", "Cliente"

    class Prioridade(models.TextChoices):
        BAIXA = "baixa", "Baixa"
        MEDIA = "media", "Média"
        ALTA = "alta", "Alta"
        CRITICA = "critica", "Crítica"

    class Situacao(models.TextChoices):
        ABERTA = "aberta", "Aberta"
        EM_ANDAMENTO = "em_andamento", "Em andamento"
        AGUARDANDO = "aguardando", "Aguardando terceiros"
        CONCLUIDA = "concluida", "Concluída"
        CANCELADA = "cancelada", "Cancelada"

    ABERTAS = (Situacao.ABERTA, Situacao.EM_ANDAMENTO, Situacao.AGUARDANDO)

    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.CASCADE, related_name="pendencias")
    etapa = models.ForeignKey(EtapaEmpreendimento, null=True, blank=True, on_delete=models.SET_NULL, related_name="pendencias")
    titulo = models.CharField(max_length=250)
    descricao = models.TextField(blank=True)
    origem = models.CharField(max_length=20, choices=Origem.choices)
    fundamento = models.CharField(max_length=300, help_text="Ofício, item do checklist, ata, protocolo…")
    protocolo = models.ForeignKey(Protocolo, null=True, blank=True, on_delete=models.SET_NULL, related_name="pendencias")
    reuniao = models.ForeignKey(Reuniao, null=True, blank=True, on_delete=models.SET_NULL, related_name="encaminhamentos")

    responsavel_usuario = models.ForeignKey(Usuario, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    responsavel_pessoa = models.ForeignKey(Pessoa, null=True, blank=True, on_delete=models.SET_NULL, related_name="pendencias")
    responsavel_orgao = models.ForeignKey(Orgao, null=True, blank=True, on_delete=models.SET_NULL, related_name="pendencias")

    prazo = models.DateField(null=True, blank=True)
    prioridade = models.CharField(max_length=10, choices=Prioridade.choices, default=Prioridade.MEDIA)
    impeditiva = models.BooleanField(default=False)
    proxima_providencia = models.CharField(max_length=300)
    situacao = models.CharField(max_length=20, choices=Situacao.choices, default=Situacao.ABERTA)
    como_atendida = models.TextField(blank=True)
    motivo = models.TextField(blank=True, help_text="Motivo de cancelamento ou reabertura.")
    criado_por = models.ForeignKey(Usuario, null=True, on_delete=models.SET_NULL, related_name="+")
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    concluida_em = models.DateTimeField(null=True, blank=True)
    concluida_por = models.ForeignKey(Usuario, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-impeditiva", "prazo", "-id"]
        verbose_name = "pendência"

    def __str__(self):
        return self.titulo

    @property
    def responsavel_nome(self) -> str:
        if self.responsavel_usuario_id:
            return self.responsavel_usuario.nome
        if self.responsavel_pessoa_id:
            return self.responsavel_pessoa.nome
        if self.responsavel_orgao_id:
            return self.responsavel_orgao.nome
        return ""

    @property
    def responsavel_chave(self) -> str:
        if self.responsavel_usuario_id:
            return f"usuario:{self.responsavel_usuario_id}"
        if self.responsavel_pessoa_id:
            return f"pessoa:{self.responsavel_pessoa_id}"
        if self.responsavel_orgao_id:
            return f"orgao:{self.responsavel_orgao_id}"
        return "sem"

    @property
    def aberta(self) -> bool:
        return self.situacao in self.ABERTAS

    @property
    def atrasada(self) -> bool:
        return bool(self.aberta and self.prazo and self.prazo < timezone.localdate())


class Evidencia(ModeloImutavel):
    pendencia = models.ForeignKey(Pendencia, on_delete=models.PROTECT, related_name="evidencias")
    descricao = models.TextField()
    arquivo = models.FileField(upload_to=caminho_privado, null=True, blank=True, max_length=300)
    nome_original = models.CharField(max_length=255, blank=True)
    sha256 = models.CharField(max_length=64, blank=True)
    versao_documento = models.ForeignKey(VersaoDocumento, null=True, blank=True, on_delete=models.PROTECT)
    registrada_por = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    registrada_em = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-registrada_em"]
        verbose_name = "evidência"


class Exigencia(models.Model):
    class Situacao(models.TextChoices):
        ABERTA = "aberta", "Aguardando resposta"
        RESPONDIDA = "respondida", "Respondida — aguardando órgão"
        ATENDIDA = "atendida", "Atendida"
        NAO_ATENDIDA = "nao_atendida", "Não atendida"

    protocolo = models.ForeignKey(Protocolo, on_delete=models.CASCADE, related_name="exigencias")
    descricao = models.TextField()
    recebida_em = models.DateField()
    prazo_resposta = models.DateField(null=True, blank=True)
    pendencia = models.OneToOneField(Pendencia, null=True, on_delete=models.SET_NULL, related_name="exigencia")
    situacao = models.CharField(max_length=20, choices=Situacao.choices, default=Situacao.ABERTA)
    manifestacao = models.TextField(blank=True)
    manifestada_em = models.DateField(null=True, blank=True)
    criado_por = models.ForeignKey(Usuario, null=True, on_delete=models.SET_NULL, related_name="+")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recebida_em", "-id"]
        verbose_name = "exigência"


class Resposta(ModeloImutavel):
    exigencia = models.ForeignKey(Exigencia, on_delete=models.PROTECT, related_name="respostas")
    descricao = models.TextField()
    enviada_em = models.DateField()
    comprovante = models.FileField(upload_to=caminho_privado, null=True, blank=True, max_length=300)
    nome_original = models.CharField(max_length=255, blank=True)
    sha256 = models.CharField(max_length=64, blank=True)
    registrada_por = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    registrada_em = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-registrada_em"]


class Decisao(ModeloImutavel):
    class Tipo(models.TextChoices):
        APROVACAO = "aprovacao", "Aprovação"
        LICENCA = "licenca", "Licença"
        REGISTRO = "registro", "Registro"
        CONTRATO = "contrato", "Contrato"
        RESULTADO = "resultado", "Resultado de análise"
        INDEFERIMENTO = "indeferimento", "Indeferimento"

    empreendimento = models.ForeignKey(Empreendimento, on_delete=models.PROTECT, related_name="decisoes")
    protocolo = models.ForeignKey(Protocolo, null=True, blank=True, on_delete=models.PROTECT, related_name="decisoes")
    etapa = models.ForeignKey(EtapaEmpreendimento, null=True, blank=True, on_delete=models.PROTECT, related_name="decisoes")
    orgao = models.ForeignKey(Orgao, on_delete=models.PROTECT)
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    data = models.DateField()
    descricao = models.TextField()
    arquivo = models.FileField(upload_to=caminho_privado, max_length=300)
    nome_original = models.CharField(max_length=255)
    sha256 = models.CharField(max_length=64)
    registrada_por = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    registrada_em = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-data", "-id"]
        verbose_name = "decisão"


# ---------------------------------------------------------------------------
# Controle
# ---------------------------------------------------------------------------
class Evento(ModeloImutavel):
    """Histórico imutável: autor, data, IP, antes e depois (RF-27)."""

    empreendimento = models.ForeignKey(Empreendimento, null=True, blank=True, on_delete=models.PROTECT, related_name="eventos")
    usuario = models.ForeignKey(Usuario, null=True, on_delete=models.PROTECT, related_name="+")
    acao = models.CharField(max_length=40)
    entidade = models.CharField(max_length=60)
    entidade_id = models.CharField(max_length=40, blank=True)
    descricao = models.CharField(max_length=500)
    antes = models.JSONField(null=True, blank=True)
    depois = models.JSONField(null=True, blank=True)
    ip = models.GenericIPAddressField(null=True)
    criado_em = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-criado_em", "-id"]
        verbose_name = "evento do histórico"


class MedicaoIndicador(ModeloImutavel):
    class Indicador(models.TextChoices):
        TEMPO_DOSSIE = "tempo_dossie", "Tempo para organizar o dossiê (dias)"
        DEVOLUCOES = "devolucoes", "Devoluções documentais"
        SEM_RESPONSAVEL = "sem_responsavel", "Pendências sem responsável"
        TEMPO_EXIGENCIA = "tempo_exigencia", "Tempo de resposta às exigências (dias)"

    class Tipo(models.TextChoices):
        INICIAL = "inicial", "Situação inicial"
        ACOMPANHAMENTO = "acompanhamento", "Acompanhamento"

    indicador = models.CharField(max_length=30, choices=Indicador.choices)
    tipo = models.CharField(max_length=20, choices=Tipo.choices, default=Tipo.INICIAL)
    valor = models.DecimalField(max_digits=10, decimal_places=2)
    metodo = models.TextField(help_text="Como a medição foi feita (fontes, dossiês considerados).")
    data = models.DateField(default=timezone.localdate)
    registrada_por = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="+")
    registrada_em = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-data", "-id"]


# ---------------------------------------------------------------------------
# Agente Prumo: verificação contínua, notificações e conversa
# ---------------------------------------------------------------------------
class NotificacaoAgente(models.Model):
    """Achado persistido pelo Agente Prumo para um usuário.

    A chave é o "impressão digital" do achado: enquanto ele existir, a notificação
    é atualizada em vez de duplicada; quando some, é marcada como resolvida.
    """

    class Gravidade(models.TextChoices):
        CRITICA = "critica", "Crítica"
        ALTA = "alta", "Alta"
        MEDIA = "media", "Média"
        BAIXA = "baixa", "Baixa"

    class Tipo(models.TextChoices):
        STATUS = "status", "Status do processo"
        DOCUMENTO = "documento", "Documento"
        PENDENCIA = "pendencia", "Pendência"
        PRAZO = "prazo", "Prazo"
        EXIGENCIA = "exigencia", "Exigência"
        EDITAL = "edital", "Habilitação CAIXA"
        SISTEMA = "sistema", "Sistema"

    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="notificacoes_agente")
    empreendimento = models.ForeignKey(
        Empreendimento, null=True, blank=True, on_delete=models.CASCADE, related_name="notificacoes_agente"
    )
    tipo = models.CharField(max_length=20, choices=Tipo.choices, default=Tipo.STATUS)
    gravidade = models.CharField(max_length=10, choices=Gravidade.choices, default=Gravidade.MEDIA)
    titulo = models.CharField(max_length=250)
    detalhe = models.TextField(blank=True)
    link = models.CharField(max_length=300, blank=True)
    chave = models.CharField(max_length=220)
    lida_em = models.DateTimeField(null=True, blank=True)
    resolvida_em = models.DateTimeField(null=True, blank=True)
    criada_em = models.DateTimeField(auto_now_add=True)
    atualizada_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-criada_em", "-id"]
        verbose_name = "notificação do agente"
        constraints = [
            models.UniqueConstraint(fields=["usuario", "chave"], name="notificacao_agente_unica"),
        ]

    def __str__(self):
        return self.titulo


class MensagemAgente(models.Model):
    """Histórico da conversa entre o usuário e o Agente Prumo (uma thread por usuário)."""

    class Papel(models.TextChoices):
        USUARIO = "usuario", "Usuário"
        AGENTE = "agente", "Agente"

    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="mensagens_agente")
    papel = models.CharField(max_length=10, choices=Papel.choices)
    conteudo = models.TextField()
    dados = models.JSONField(null=True, blank=True)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["criada_em", "id"]
        verbose_name = "mensagem do agente"

    def __str__(self):
        return f"{self.get_papel_display()}: {self.conteudo[:60]}"
