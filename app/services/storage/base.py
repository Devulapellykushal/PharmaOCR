"""Base storage backend interface."""
from abc import ABC, abstractmethod
from typing import BinaryIO, Optional
from app.core.config import settings


class StorageBackend(ABC):
    """Abstract base class for storage backends."""
    
    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the storage backend."""
        pass
    
    @abstractmethod
    async def store_file(
        self,
        file: BinaryIO,
        storage_path: str,
        content_type: Optional[str] = None
    ) -> None:
        """Store a file at the given path."""
        pass
    
    @abstractmethod
    async def retrieve_file(self, storage_path: str) -> BinaryIO:
        """Retrieve a file from storage."""
        pass
    
    @abstractmethod
    async def delete_file(self, storage_path: str) -> bool:
        """Delete a file from storage."""
        pass
    
    @abstractmethod
    async def file_exists(self, storage_path: str) -> bool:
        """Check if a file exists."""
        pass
    
    @abstractmethod
    async def close(self) -> None:
        """Close the storage backend."""
        pass


def get_storage_backend() -> StorageBackend:
    """Factory function to get the appropriate storage backend."""
    backend_name = settings.storage_backend
    
    if backend_name == "local":
        from app.services.storage.local import LocalStorageBackend
        return LocalStorageBackend()
    elif backend_name == "s3":
        from app.services.storage.s3 import S3StorageBackend
        return S3StorageBackend()
    elif backend_name == "gcs":
        from app.services.storage.gcs import GCSStorageBackend
        return GCSStorageBackend()
    elif backend_name == "azure":
        from app.services.storage.azure import AzureStorageBackend
        return AzureStorageBackend()
    else:
        raise ValueError(f"Unsupported storage backend: {backend_name}")

