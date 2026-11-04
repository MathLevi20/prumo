"""Validação de uploads, hash SHA-256 e download autorizado (cap. 8.1 e 12.1)."""
import hashlib
import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from rest_framework.exceptions import ValidationError


def validar_arquivo(arquivo, campo: str = "arquivo") -> None:
    if arquivo is None:
        raise ValidationError({campo: "Envie um arquivo."})
    extensao = Path(arquivo.name).suffix.lower().lstrip(".")
    if extensao not in settings.ARQUIVO_EXTENSOES_PERMITIDAS:
        permitidas = ", ".join(sorted(settings.ARQUIVO_EXTENSOES_PERMITIDAS))
        raise ValidationError({campo: f"Tipo de arquivo não permitido (.{extensao}). Aceitos: {permitidas}."})
    limite = settings.ARQUIVO_TAMANHO_MAXIMO_MB * 1024 * 1024
    if arquivo.size > limite:
        raise ValidationError({campo: f"Arquivo maior que {settings.ARQUIVO_TAMANHO_MAXIMO_MB} MB."})
    if arquivo.size == 0:
        raise ValidationError({campo: "O arquivo está vazio."})


def sha256_de(arquivo) -> str:
    resumo = hashlib.sha256()
    for bloco in arquivo.chunks():
        resumo.update(bloco)
    arquivo.seek(0)
    return resumo.hexdigest()


def sha256_do_disco(caminho: Path) -> str:
    resumo = hashlib.sha256()
    with open(caminho, "rb") as fp:
        for bloco in iter(lambda: fp.read(1024 * 1024), b""):
            resumo.update(bloco)
    return resumo.hexdigest()


def resposta_download(campo_arquivo, nome_original: str) -> FileResponse:
    if not campo_arquivo:
        raise Http404
    try:
        fp = campo_arquivo.open("rb")
    except FileNotFoundError:
        raise Http404
    tipo, _ = mimetypes.guess_type(nome_original)
    resposta = FileResponse(fp, as_attachment=True, filename=nome_original, content_type=tipo or "application/octet-stream")
    resposta["Cache-Control"] = "no-store"
    resposta["X-Content-Type-Options"] = "nosniff"
    return resposta
