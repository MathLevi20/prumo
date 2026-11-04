import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from nucleo import auditoria

from . import mfa
from .integracao import gerar_chave
from .middleware import _ip
from .models import ChaveIntegracao, TentativaLogin, Usuario
from .permissoes import SomenteAdministrador, SomenteInterno


def dados_usuario(u: Usuario) -> dict:
    return {
        "id": u.id,
        "nome": u.nome,
        "email": u.email,
        "papel": u.papel,
        "papel_label": u.get_papel_display(),
        "telefone": u.telefone,
        "deve_trocar_senha": u.deve_trocar_senha,
        "interno": u.interno,
        "administrador": u.administrador,
        "mfa_ativo": u.mfa_ativo,
        "orgao": u.orgao_id,
        "orgao_nome": u.orgao.nome if u.orgao_id else None,
    }


def gerar_senha_provisoria() -> str:
    return secrets.token_urlsafe(12)


@api_view(["GET"])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def csrf(request):
    return Response({"ok": True})


@api_view(["POST"])
@permission_classes([AllowAny])
def entrar(request):
    SessionAuthentication().enforce_csrf(request)
    email = (request.data.get("email") or "").strip().lower()
    senha = request.data.get("senha") or ""
    ip = _ip(request)
    janela = timezone.now() - timedelta(minutes=settings.LOGIN_JANELA_MINUTOS)

    ultimo_sucesso = (
        TentativaLogin.objects.filter(email=email, sucesso=True).order_by("-criado_em").values_list("criado_em", flat=True).first()
    )
    inicio = max(janela, ultimo_sucesso) if ultimo_sucesso else janela
    falhas_conta = TentativaLogin.objects.filter(email=email, sucesso=False, criado_em__gt=inicio).count()
    falhas_ip = TentativaLogin.objects.filter(ip=ip, sucesso=False, criado_em__gt=janela).count() if ip else 0
    if falhas_conta >= settings.LOGIN_MAX_FALHAS_CONTA or falhas_ip >= settings.LOGIN_MAX_FALHAS_IP:
        return Response(
            {"detail": f"Muitas tentativas sem sucesso. Aguarde {settings.LOGIN_JANELA_MINUTOS} minutos e tente de novo."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    usuario = authenticate(request, username=email, password=senha) if email and senha else None
    TentativaLogin.objects.create(email=email[:254], ip=ip, sucesso=usuario is not None)
    if usuario is None:
        restantes = settings.LOGIN_MAX_FALHAS_CONTA - falhas_conta - 1
        aviso = f" Restam {restantes} tentativa(s)." if 0 < restantes <= 2 else ""
        return Response({"detail": "E-mail ou senha incorretos." + aviso}, status=status.HTTP_400_BAD_REQUEST)

    if usuario.mfa_ativo:
        # Primeira etapa concluída: guarda a identidade pendente por 5 minutos até o código TOTP.
        request.session["mfa_pendente"] = {"id": usuario.id, "ate": (timezone.now() + timedelta(minutes=5)).isoformat()}
        return Response({"mfa_requerido": True, "nome": usuario.nome.split(" ")[0]})

    login(request, usuario)
    auditoria.registrar(request, "login", usuario, f"Entrada na plataforma: {usuario.nome}", entidade="conta")
    return Response(dados_usuario(usuario))


@api_view(["POST"])
@permission_classes([AllowAny])
def entrar_mfa(request):
    """Segunda etapa do login: código de 6 dígitos do aplicativo autenticador."""
    SessionAuthentication().enforce_csrf(request)
    pendente = request.session.get("mfa_pendente")
    if not pendente or timezone.now().isoformat() > pendente["ate"]:
        request.session.pop("mfa_pendente", None)
        return Response({"detail": "A verificação expirou. Entre novamente com e-mail e senha."}, status=status.HTTP_400_BAD_REQUEST)
    usuario = Usuario.objects.filter(pk=pendente["id"], is_active=True).first()
    ip = _ip(request)
    if usuario is None:
        return Response({"detail": "Conta indisponível."}, status=status.HTTP_400_BAD_REQUEST)
    janela = timezone.now() - timedelta(minutes=settings.LOGIN_JANELA_MINUTOS)
    if TentativaLogin.objects.filter(email=usuario.email + "#mfa", sucesso=False, criado_em__gt=janela).count() >= settings.LOGIN_MAX_FALHAS_CONTA:
        return Response({"detail": "Muitos códigos incorretos. Aguarde 15 minutos."}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    if not mfa.codigo_valido(usuario.mfa_segredo, request.data.get("codigo", "")):
        TentativaLogin.objects.create(email=usuario.email + "#mfa", ip=ip, sucesso=False)
        return Response({"detail": "Código incorreto ou expirado. Confira o relógio do celular."}, status=status.HTTP_400_BAD_REQUEST)
    request.session.pop("mfa_pendente", None)
    login(request, usuario)
    auditoria.registrar(request, "login", usuario, f"Entrada na plataforma com 2 etapas: {usuario.nome}", entidade="conta")
    return Response(dados_usuario(usuario))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mfa_configurar(request):
    """Gera um novo segredo (ainda inativo) e devolve o QR code para o aplicativo autenticador."""
    usuario: Usuario = request.user
    segredo = mfa.novo_segredo()
    request.session["mfa_novo_segredo"] = segredo
    endereco = mfa.uri(usuario, segredo)
    return Response({"segredo": segredo, "uri": endereco, "qr": mfa.qr_svg_data_uri(endereco)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mfa_ativar(request):
    usuario: Usuario = request.user
    segredo = request.session.get("mfa_novo_segredo")
    if not segredo:
        raise ValidationError({"codigo": "Gere o QR code novamente."})
    if not mfa.codigo_valido(segredo, request.data.get("codigo", "")):
        raise ValidationError({"codigo": "Código incorreto. Digite o número exibido agora no aplicativo."})
    usuario.mfa_segredo = segredo
    usuario.mfa_ativo = True
    usuario.save(update_fields=["mfa_segredo", "mfa_ativo"])
    request.session.pop("mfa_novo_segredo", None)
    auditoria.registrar(request, "senha", usuario, f"Login em duas etapas ativado por {usuario.nome}", entidade="conta")
    return Response(dados_usuario(usuario))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mfa_desativar(request):
    usuario: Usuario = request.user
    if not usuario.check_password(request.data.get("senha") or ""):
        raise ValidationError({"senha": "Senha incorreta."})
    usuario.mfa_ativo = False
    usuario.mfa_segredo = ""
    usuario.save(update_fields=["mfa_segredo", "mfa_ativo"])
    auditoria.registrar(request, "senha", usuario, f"Login em duas etapas desativado por {usuario.nome}", entidade="conta")
    return Response(dados_usuario(usuario))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def sair(request):
    logout(request)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@permission_classes([AllowAny])
def eu(request):
    if not request.user.is_authenticated:
        return Response({"detail": "Não autenticado."}, status=status.HTTP_401_UNAUTHORIZED)
    return Response(dados_usuario(request.user))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def trocar_senha(request):
    usuario: Usuario = request.user
    nova = request.data.get("nova_senha") or ""
    if not usuario.deve_trocar_senha:
        if not usuario.check_password(request.data.get("senha_atual") or ""):
            raise ValidationError({"senha_atual": "Senha atual incorreta."})
    if usuario.check_password(nova):
        raise ValidationError({"nova_senha": "A nova senha deve ser diferente da atual."})
    try:
        validate_password(nova, usuario)
    except DjangoValidationError as erro:
        raise ValidationError({"nova_senha": list(erro.messages)})
    usuario.set_password(nova)
    usuario.deve_trocar_senha = False
    usuario.save()
    update_session_auth_hash(request, usuario)
    auditoria.registrar(request, "senha", usuario, f"Senha definida por {usuario.nome}", entidade="conta")
    return Response(dados_usuario(usuario))


class UsuarioSerializer(serializers.ModelSerializer):
    papel_label = serializers.CharField(source="get_papel_display", read_only=True)
    orgao_nome = serializers.CharField(source="orgao.nome", read_only=True, default=None)

    class Meta:
        model = Usuario
        fields = ["id", "nome", "email", "papel", "papel_label", "telefone", "is_active", "deve_trocar_senha", "criado_em",
                  "last_login", "orgao", "orgao_nome", "mfa_ativo"]
        read_only_fields = ["deve_trocar_senha", "criado_em", "last_login", "mfa_ativo"]

    def validate_email(self, valor):
        return valor.strip().lower()

    def validate(self, dados):
        papel = dados.get("papel", getattr(self.instance, "papel", None))
        orgao = dados.get("orgao", getattr(self.instance, "orgao", None))
        if papel == Usuario.Papel.ORGAO and not orgao:
            raise serializers.ValidationError({"orgao": "Informe o órgão que o usuário representa."})
        if papel != Usuario.Papel.ORGAO:
            dados["orgao"] = None
        return dados


class UsuarioViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Gestão de contas pelo administrador (RF-28)."""

    permission_classes = [SomenteAdministrador]
    serializer_class = UsuarioSerializer
    queryset = Usuario.objects.all()
    http_method_names = ["get", "post", "patch", "head", "options"]
    search_fields = ["nome", "email"]
    filterset_fields = ["papel", "is_active"]

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        senha = gerar_senha_provisoria()
        usuario = Usuario.objects.create_user(password=senha, deve_trocar_senha=True, **ser.validated_data)
        auditoria.registrar(request, "criacao", usuario, f"Conta criada: {usuario.nome} ({usuario.get_papel_display()})", entidade="conta")
        return Response({**self.get_serializer(usuario).data, "senha_provisoria": senha}, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        alvo = serializer.instance
        if alvo == self.request.user and (
            serializer.validated_data.get("is_active") is False or serializer.validated_data.get("papel", alvo.papel) != alvo.papel
        ):
            raise ValidationError({"detail": "Você não pode desativar nem rebaixar a própria conta."})
        antes = {"papel": alvo.papel, "is_active": alvo.is_active, "nome": alvo.nome}
        usuario = serializer.save()
        depois = {"papel": usuario.papel, "is_active": usuario.is_active, "nome": usuario.nome}
        auditoria.registrar(self.request, "alteracao", usuario, f"Conta alterada: {usuario.nome}", antes=antes, depois=depois, entidade="conta")

    @action(detail=True, methods=["post"], url_path="senha-provisoria")
    def senha_provisoria(self, request, pk=None):
        usuario = self.get_object()
        senha = gerar_senha_provisoria()
        usuario.set_password(senha)
        usuario.deve_trocar_senha = True
        usuario.save()
        TentativaLogin.objects.filter(email=usuario.email, sucesso=False).delete()
        auditoria.registrar(request, "senha", usuario, f"Senha provisória gerada para {usuario.nome}", entidade="conta")
        return Response({"senha_provisoria": senha})

    @action(detail=True, methods=["post"], url_path="redefinir-mfa")
    def redefinir_mfa(self, request, pk=None):
        """Para quem perdeu o celular: desativa as 2 etapas; o usuário configura de novo."""
        usuario = self.get_object()
        usuario.mfa_ativo = False
        usuario.mfa_segredo = ""
        usuario.save(update_fields=["mfa_ativo", "mfa_segredo"])
        auditoria.registrar(request, "senha", usuario, f"Login em duas etapas redefinido para {usuario.nome}", entidade="conta")
        return Response({"ok": True})


class ChaveSerializer(serializers.ModelSerializer):
    ativa = serializers.BooleanField(read_only=True)
    orgao_nome = serializers.CharField(source="orgao.nome", read_only=True, default=None)

    class Meta:
        model = ChaveIntegracao
        fields = ["id", "nome", "prefixo", "escopos", "orgao", "orgao_nome", "empreendimentos", "criada_em", "ultimo_uso",
                  "revogada_em", "ativa"]
        read_only_fields = ["prefixo", "criada_em", "ultimo_uso", "revogada_em"]

    def validate_escopos(self, valor):
        validos = set(ChaveIntegracao.Escopo.values)
        if not valor or not set(valor) <= validos:
            raise serializers.ValidationError("Escolha ao menos um escopo válido.")
        return valor

    def validate(self, dados):
        if "exigencias:escrita" in dados.get("escopos", []) and not dados.get("orgao"):
            raise serializers.ValidationError({"orgao": "Escrita de exigências exige vincular a chave a um órgão."})
        return dados


class ChaveViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    """Chaves de API para integrações autorizadas, com escopos (critério 2 do edital)."""

    permission_classes = [SomenteAdministrador]
    serializer_class = ChaveSerializer
    queryset = ChaveIntegracao.objects.select_related("orgao").prefetch_related("empreendimentos")

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        completa, prefixo, digest = gerar_chave()
        chave = ser.save(prefixo=prefixo, hash=digest, criada_por=request.user)
        auditoria.registrar(request, "acesso", chave, f"Chave de integração criada: {chave.nome} ({', '.join(chave.escopos)})",
                            entidade="chave de integração")
        return Response({**self.get_serializer(chave).data, "chave": completa}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def revogar(self, request, pk=None):
        chave = self.get_object()
        chave.revogada_em = timezone.now()
        chave.save(update_fields=["revogada_em"])
        auditoria.registrar(request, "acesso", chave, f"Chave de integração revogada: {chave.nome}", entidade="chave de integração")
        return Response(self.get_serializer(chave).data)


@api_view(["GET"])
@permission_classes([SomenteInterno])
def equipe(request):
    """Contas ativas para escolher responsáveis (equipe e profissionais)."""
    usuarios = Usuario.objects.filter(is_active=True).exclude(papel__in=[Usuario.Papel.CLIENTE, Usuario.Papel.ORGAO])
    return Response([{"id": u.id, "nome": u.nome, "papel": u.papel, "papel_label": u.get_papel_display()} for u in usuarios])
