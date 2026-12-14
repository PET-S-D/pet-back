"""
TOTP (RFC 6238) para o segundo fator de admin/gestor (S11-03).

Implementação mínima sobre a stdlib (sem dependência extra). Compatível com
Google Authenticator, Authy, etc. (SHA1, 6 dígitos, passo de 30s).
"""

import base64
import hashlib
import hmac
import os
import struct
import time
from urllib.parse import quote

PASSO = 30
DIGITOS = 6


def gerar_secret():
    """Segredo base32 (160 bits) para provisionar o autenticador."""
    return base64.b32encode(os.urandom(20)).decode("utf-8")


def _hotp(secret_b32, contador):
    chave = base64.b32decode(secret_b32)
    msg = struct.pack(">Q", contador)
    h = hmac.new(chave, msg, hashlib.sha1).digest()
    o = h[-1] & 0x0F
    fim = o + 4
    trecho = h[o:fim]
    codigo = (struct.unpack(">I", trecho)[0] & 0x7FFFFFFF) % (10**DIGITOS)
    return str(codigo).zfill(DIGITOS)


def verificar(secret_b32, codigo, janela=1):
    """True se `codigo` casa com o TOTP (tolera ±`janela` passos de clock)."""
    if not secret_b32 or not codigo:
        return False
    codigo = "".join(ch for ch in str(codigo) if ch.isdigit())
    if len(codigo) != DIGITOS:
        return False
    try:
        agora = int(time.time() // PASSO)
        for delta in range(-janela, janela + 1):
            if hmac.compare_digest(_hotp(secret_b32, agora + delta), codigo):
                return True
    except (ValueError, TypeError):
        return False
    return False


def otpauth_uri(secret_b32, email, emissor="Matriciamente"):
    """URI otpauth:// para gerar o QR Code no autenticador."""
    label = quote(f"{emissor}:{email}")
    return (
        f"otpauth://totp/{label}?secret={secret_b32}"
        f"&issuer={quote(emissor)}&period={PASSO}&digits={DIGITOS}"
    )
