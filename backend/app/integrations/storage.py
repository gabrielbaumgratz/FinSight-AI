"""Armazenamento de arquivos endereçado por conteúdo (SHA-256). Local agora; S3 depois."""

import hashlib
from pathlib import Path

from app.core.config import get_settings


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class LocalStorage:
    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or get_settings().storage_dir).resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Invalid storage key")
        return path

    def put(self, organization_id: str, digest: str, data: bytes, suffix: str) -> str:
        key = f"{organization_id}/{digest[:2]}/{digest}{suffix}"
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
        return key

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def path(self, key: str) -> Path:
        return self._path(key)


def get_storage() -> LocalStorage:
    return LocalStorage()
