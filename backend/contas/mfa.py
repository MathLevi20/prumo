"""Login em duas etapas por código TOTP (aplicativos autenticadores) — Anexo VI do edital."""
import base64
import io

import pyotp
import qrcode
import qrcode.image.svg

EMISSOR = "Prumo · Repasse CCA"


def novo_segredo() -> str:
    return pyotp.random_base32()


def uri(usuario, segredo: str) -> str:
    return pyotp.TOTP(segredo).provisioning_uri(name=usuario.email, issuer_name=EMISSOR)


def qr_svg_data_uri(texto: str) -> str:
    imagem = qrcode.make(texto, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
    buffer = io.BytesIO()
    imagem.save(buffer)
    return "data:image/svg+xml;base64," + base64.b64encode(buffer.getvalue()).decode()


def codigo_valido(segredo: str, codigo: str) -> bool:
    codigo = "".join(ch for ch in (codigo or "") if ch.isdigit())
    return bool(segredo and len(codigo) == 6 and pyotp.TOTP(segredo).verify(codigo, valid_window=1))
