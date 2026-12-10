from pathlib import Path
from urllib.parse import quote
from app.core.security import sign_media_key
from app.services.storage.base import StorageDriver

class LocalStorageDriver(StorageDriver):

    def __init__(self, base_dir: str = "./media_storage"):
        self.base_path = Path(base_dir).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _resolve_path(self, object_key: str) -> Path:
        safe_key = object_key.lstrip("/")
        resolved = (self.base_path / safe_key).resolve()
        if resolved != self.base_path and self.base_path not in resolved.parents:
            raise ValueError("Invalid media path")
        return resolved

    async def save_file(self, object_key: str, data: bytes, content_type: str = "image/jpeg") -> int:
        file_path = self._resolve_path(object_key)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_bytes(data)
        return len(data)

    async def get_url(self, object_key: str, expire_seconds: int = 600) -> str:
        clean_key = object_key.lstrip("/")
        exp, sig = sign_media_key(clean_key, expire_seconds=expire_seconds)
        encoded_key = quote(clean_key, safe="/")
        return f"/api/v1/media/{encoded_key}?exp={exp}&sig={sig}"

    async def read_file(self, object_key: str) -> bytes:
        file_path = self._resolve_path(object_key)
        if not file_path.is_file():
            raise FileNotFoundError(f"Object {object_key} not found")
        return file_path.read_bytes()

    async def delete_file(self, object_key: str) -> bool:
        file_path = self._resolve_path(object_key)
        if file_path.is_file():
            file_path.unlink()
            return True
        return False

    async def file_exists(self, object_key: str) -> bool:
        file_path = self._resolve_path(object_key)
        return file_path.is_file()
