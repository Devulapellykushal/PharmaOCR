"""Google Cloud Storage backend."""
from typing import BinaryIO, Optional

from app.services.storage.base import StorageBackend


class GCSStorageBackend(StorageBackend):
    """Google Cloud Storage implementation."""
    
    def __init__(self):
        """Initialize GCS storage backend."""
        raise NotImplementedError("GCS storage backend not yet implemented")
    
    async def initialize(self) -> None:
        """Initialize GCS client."""
        raise NotImplementedError
    
    async def store_file(
        self,
        file: BinaryIO,
        storage_path: str,
        content_type: Optional[str] = None
    ) -> None:
        """Store file to GCS."""
        raise NotImplementedError
    
    async def retrieve_file(self, storage_path: str) -> BinaryIO:
        """Retrieve file from GCS."""
        raise NotImplementedError
    
    async def delete_file(self, storage_path: str) -> bool:
        """Delete file from GCS."""
        raise NotImplementedError
    
    async def file_exists(self, storage_path: str) -> bool:
        """Check if file exists in GCS."""
        raise NotImplementedError
    
    async def close(self) -> None:
        """Close GCS client."""
        raise NotImplementedError

