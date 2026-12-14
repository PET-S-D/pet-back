"""
Criptografia em repouso para campos de texto clínico (LGPD — S11-02).

`EncryptedTextField` guarda o conteúdo cifrado (Fernet / AES-128-CBC + HMAC)
no banco e decifra de forma transparente ao ler. Protege descrição, parecer e
devolutiva — dados sensíveis de saúde — contra vazamento de dump/backup do BD.

Chave:
  - `FIELD_ENCRYPTION_KEY` (env): chave Fernet urlsafe-base64 de 32 bytes.
  - Sem a env, deriva uma chave de `SECRET_KEY` (bom para dev/teste; em produção
    defina a env dedicada para que rotacionar o SECRET_KEY não torne os dados
    ilegíveis).

Compatibilidade: valores legados em texto puro continuam legíveis (ao decifrar
falhar, devolve o texto como está) e passam a ser cifrados no próximo save/na
migração de dados.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import models

_fernet_cache = None


def _derivar_chave():
    digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def get_fernet():
    global _fernet_cache
    if _fernet_cache is None:
        chave = getattr(settings, "FIELD_ENCRYPTION_KEY", "") or ""
        if not chave:
            chave = _derivar_chave()
        elif isinstance(chave, str):
            chave = chave.encode("utf-8")
        _fernet_cache = Fernet(chave)
    return _fernet_cache


class EncryptedTextField(models.TextField):
    """TextField cifrado em repouso (transparente na aplicação)."""

    def from_db_value(self, value, expression, connection):
        if value is None or value == "":
            return value
        try:
            return get_fernet().decrypt(value.encode("utf-8")).decode("utf-8")
        except (InvalidToken, ValueError):
            # Valor legado ainda em texto puro — devolve como está.
            return value

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None or value == "":
            return value
        return get_fernet().encrypt(value.encode("utf-8")).decode("utf-8")
