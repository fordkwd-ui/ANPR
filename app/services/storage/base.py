from abc import ABC, abstractmethod

class StorageDriver(ABC):

    @abstractmethod
    async def save_file(self, object_key: str, data: bytes, content_type: str = "image/jpeg") -> int:
        pass

    @abstractmethod
    async def get_url(self, object_key: str, expire_seconds: int = 600) -> str:
        pass

    @abstractmethod
    async def read_file(self, object_key: str) -> bytes:
        pass

    @abstractmethod
    async def delete_file(self, object_key: str) -> bool:
        pass

    @abstractmethod
    async def file_exists(self, object_key: str) -> bool:
        pass
