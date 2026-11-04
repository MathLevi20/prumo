from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from nucleo.imutavel import ModeloImutavel


class GerenciadorUsuarios(BaseUserManager):
    use_in_migrations = True

    def _criar(self, email, password, **extra):
        if not email:
            raise ValueError("Informe o e-mail.")
        usuario = self.model(email=self.normalize_email(email).lower(), **extra)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_user(self, email, password=None, **extra):
        extra.setdefault("papel", Usuario.Papel.EQUIPE)
        return self._criar(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, papel=Usuario.Papel.ADMIN)
        return self._criar(email, password, **extra)


class Usuario(AbstractBaseUser, PermissionsMixin):
    """Conta de acesso. Os quatro perfis seguem o capítulo 5.2 do documento de abertura."""

    class Papel(models.TextChoices):
        ADMIN = "admin", "Administrador"
        EQUIPE = "equipe", "Equipe interna"
        PROFISSIONAL = "profissional", "Profissional restrito"
        CLIENTE = "cliente", "Cliente"
        ORGAO = "orgao", "Órgão / agente público"

    email = models.EmailField("e-mail", unique=True)
    nome = models.CharField(max_length=150)
    papel = models.CharField(max_length=20, choices=Papel.choices, default=Papel.EQUIPE)
    telefone = models.CharField(max_length=30, blank=True)
    deve_trocar_senha = models.BooleanField(
        default=True, help_text="Senha provisória: o próximo acesso exige definir uma senha nova."
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao", null=True, blank=True, on_delete=models.PROTECT, related_name="usuarios",
        help_text="Para o perfil Órgão: CAIXA, prefeitura, cartório etc. que o usuário representa.",
    )
    mfa_ativo = models.BooleanField("login em duas etapas", default=False)
    mfa_segredo = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField("ativo", default=True)
    is_staff = models.BooleanField(default=False)
    criado_em = models.DateTimeField(default=timezone.now)

    objects = GerenciadorUsuarios()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nome"]

    class Meta:
        ordering = ["nome"]
        verbose_name = "usuário"

    def __str__(self):
        return f"{self.nome} <{self.email}>"

    @property
    def interno(self) -> bool:
        return self.papel in (self.Papel.ADMIN, self.Papel.EQUIPE)

    @property
    def administrador(self) -> bool:
        return self.papel == self.Papel.ADMIN


class TentativaLogin(models.Model):
    email = models.CharField(max_length=254, db_index=True)
    ip = models.GenericIPAddressField(null=True)
    sucesso = models.BooleanField(default=False)
    criado_em = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-criado_em"]


class RegistroAcesso(ModeloImutavel):
    """Registro imutável de cada acesso autenticado (RNF-04)."""

    usuario = models.ForeignKey(Usuario, null=True, on_delete=models.PROTECT, related_name="acessos")
    ip = models.GenericIPAddressField(null=True)
    metodo = models.CharField(max_length=10)
    caminho = models.CharField(max_length=500)
    status = models.PositiveSmallIntegerField()
    criado_em = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-criado_em"]


class ChaveIntegracao(models.Model):
    """Chave de API para integrações autorizadas (GovTechs, sistemas de órgãos, módulos externos)."""

    class Escopo(models.TextChoices):
        LEITURA_CARTEIRA = "carteira:leitura", "Ler carteira e situação dos empreendimentos"
        LEITURA_PENDENCIAS = "pendencias:leitura", "Ler pendências e prazos"
        LEITURA_DOCUMENTOS = "documentos:leitura", "Ler metadados de documentos (sem arquivos)"
        ESCRITA_EXIGENCIAS = "exigencias:escrita", "Registrar exigências em protocolos do órgão"

    nome = models.CharField(max_length=120)
    prefixo = models.CharField(max_length=12, unique=True)
    hash = models.CharField(max_length=64, unique=True)
    escopos = models.JSONField(default=list)
    orgao = models.ForeignKey("nucleo.Orgao", null=True, blank=True, on_delete=models.PROTECT)
    empreendimentos = models.ManyToManyField("nucleo.Empreendimento", blank=True, help_text="Vazio = toda a carteira.")
    criada_por = models.ForeignKey(Usuario, null=True, on_delete=models.SET_NULL, related_name="+")
    criada_em = models.DateTimeField(default=timezone.now)
    ultimo_uso = models.DateTimeField(null=True, blank=True)
    revogada_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criada_em"]
        verbose_name = "chave de integração"

    @property
    def ativa(self) -> bool:
        return self.revogada_em is None
