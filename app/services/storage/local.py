"""Local filesystem storage backend."""
import os
from pathlib import Path
from typing import BinaryIO, Optional
from io import BytesIO

from app.core.config import settings
from app.core.logging import get_logger
from app.services.storage.base import StorageBackend

logger = get_logger(__name__)


class LocalStorageBackend(StorageBackend):
    """Local filesystem storage implementation."""
    
    def __init__(self):
        """Initialize local storage backend."""
        self.base_path = Path(settings.storage_path) if settings.storage_path else None
        if not self.base_path:
            raise ValueError("STORAGE_PATH is required for local storage backend")
    
    async def initialize(self) -> None:
        """Create storage directory if it doesn't exist."""
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        # Verify write access
        test_file = self.base_path / ".write_test"
        try:
            test_file.touch()
            test_file.unlink()
            logger.info("Local storage initialized", extra_fields={"path": str(self.base_path)})
        except PermissionError:
            raise PermissionError(f"No write access to storage path: {self.base_path}")
    
    async def store_file(
        self,
        file: BinaryIO,
        storage_path: str,
        content_type: Optional[str] = None
    ) -> None:
        """Store file to local filesystem."""
        full_path = self.base_path / storage_path
        
        # Create parent directories if needed
        full_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write file
        with open(full_path, "wb") as f:
            file.seek(0)
            while chunk := file.read(8192):
                f.write(chunk)
        
        logger.debug("File stored", extra_fields={"path": storage_path})
    
    async def retrieve_file(self, storage_path: str) -> BinaryIO:
        """Retrieve file from local filesystem."""
        full_path = self.base_path / storage_path
        
        if not full_path.exists():
            raise FileNotFoundError(f"File not found: {storage_path}")
        
        with open(full_path, "rb") as f:
            content = f.read()
        
        return BytesIO(content)
    
    async def delete_file(self, storage_path: str) -> bool:
        """Delete file from local filesystem."""
        full_path = self.base_path / storage_path
        
        if not full_path.exists():
            return False
        
        full_path.unlink()
        logger.debug("File deleted", extra_fields={"path": storage_path})
        return True
    
    async def file_exists(self, storage_path: str) -> bool:
        """Check if file exists."""
        full_path = self.base_path / storage_path
        return full_path.exists()
    
    async def close(self) -> None:
        """Close storage backend (no-op for local)."""
        pass

