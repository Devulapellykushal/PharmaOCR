"""Azure Blob Storage backend."""
from typing import BinaryIO, Optional

from app.services.storage.base import StorageBackend


class AzureStorageBackend(StorageBackend):
    """Azure Blob Storage implementation."""
    
    def __init__(self):
        """Initialize Azure storage backend."""
        raise NotImplementedError("Azure storage backend not yet implemented")
    
    async def initialize(self) -> None:
        """Initialize Azure client."""
        raise NotImplementedError
    
    async def store_file(
        self,
        file: BinaryIO,
        storage_path: str,
        content_type: Optional[str] = None
    ) -> None:
        """Store file to Azure Blob."""
        raise NotImplementedError
    
    async def retrieve_file(self, storage_path: str) -> BinaryIO:
        """Retrieve file from Azure Blob."""
        raise NotImplementedError
    
    async def delete_file(self, storage_path: str) -> bool:
        """Delete file from Azure Blob."""
        raise NotImplementedError
    
    async def file_exists(self, storage_path: str) -> bool:
        """Check if file exists in Azure Blob."""
        raise NotImplementedError
    
    async def close(self) -> None:
        """Close Azure client."""
        raise NotImplementedError

