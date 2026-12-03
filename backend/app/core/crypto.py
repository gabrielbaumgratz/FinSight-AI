"""Cifra simétrica (Fernet) para segredos guardados no banco, como chaves de API de provedores.

A chave vem de FINSIGHT_CREDENTIALS_KEY (uma chave Fernet) ou, se ausente, é derivada de
FINSIGHT_JWT_SECRET. Trocar esse segredo torna as chaves salvas ilegíveis: é preciso salvá-las de novo.
"""

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


@lru_cache
def _fernet() -> Fernet:
    s = get_settings()
    explicit = s.credentials_key.get_secret_value().strip() if s.credentials_key is not None else ""
    if explicit:
        return Fernet(explicit.encode())
    digest = hashlib.sha256(b"finsight-credentials|" + s.jwt_secret.get_secret_value().encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(token: str) -> str | None:
    """Devolve None se o token não puder ser lido (segredo de cifra trocado ou dado corrompido)."""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        return None
