"""
Unified Storage Service
=======================

Provides a unified interface for document storage.
Supports MinIO (S3-compatible) and local filesystem with encryption.
"""

import os
import logging
from typing import Optional, BinaryIO, List, Protocol, runtime_checkable

logger = logging.getLogger(__name__)


@runtime_checkable
class StorageBackend(Protocol):
    """Protocol for storage backends."""
    
    async def ensure_bucket(self, bucket: str) -> bool: ...
    async def upload_file(self, file_data: BinaryIO, object_name: str, bucket: str, content_type: str, metadata: dict) -> dict: ...
    async def upload_bytes(self, data: bytes, object_name: str, bucket: str, content_type: str, metadata: dict) -> dict: ...
    async def download_file(self, object_name: str, bucket: str) -> Optional[bytes]: ...
    async def delete_file(self, object_name: str, bucket: str) -> bool: ...
    async def list_files(self, prefix: str, bucket: str, recursive: bool) -> List[dict]: ...
    async def file_exists(self, object_name: str, bucket: str) -> bool: ...
    async def get_file_info(self, object_name: str, bucket: str) -> Optional[dict]: ...
    async def health_check(self) -> bool: ...


class UnifiedStorageService:
    """
    Unified storage service that auto-selects backend.
    
    Priority:
    1. MinIO (if configured and healthy)
    2. Local filesystem (fallback)
    """
    
    def __init__(self):
        self._backend: Optional[StorageBackend] = None
        self._backend_name: str = "none"
    
    async def _get_backend(self) -> StorageBackend:
        """Get or initialize storage backend."""
        if self._backend is not None:
            return self._backend
        
        storage_provider = os.getenv("STORAGE_PROVIDER", "local").lower()
        
        if storage_provider == "minio":
            try:
                from app.services.storage_service import MinIOStorageService
                minio = MinIOStorageService()
                if await minio.health_check():
                    self._backend = minio
                    self._backend_name = "minio"
                    logger.info("Using MinIO storage backend")
                    return self._backend
            except Exception as e:
                logger.warning(f"MinIO not available: {e}")
        
        # Fallback to local storage
        from app.services.local_storage import LocalStorageService
        self._backend = LocalStorageService()
        self._backend_name = "local"
        logger.info("Using local encrypted storage backend")
        return self._backend
    
    @property
    def backend_name(self) -> str:
        """Get current backend name."""
        return self._backend_name
    
    async def ensure_bucket(self, bucket: str = "documents") -> bool:
        """Ensure storage bucket exists."""
        backend = await self._get_backend()
        return await backend.ensure_bucket(bucket)
    
    async def upload_file(
        self,
        file_data: BinaryIO,
        object_name: str,
        bucket: str = "documents",
        content_type: str = "application/octet-stream",
        metadata: dict = None
    ) -> dict:
        """Upload file to storage."""
        backend = await self._get_backend()
        return await backend.upload_file(
            file_data, object_name, bucket, content_type, metadata or {}
        )
    
    async def upload_bytes(
        self,
        data: bytes,
        object_name: str,
        bucket: str = "documents",
        content_type: str = "application/octet-stream",
        metadata: dict = None
    ) -> dict:
        """Upload bytes to storage."""
        backend = await self._get_backend()
        return await backend.upload_bytes(
            data, object_name, bucket, content_type, metadata or {}
        )
    
    async def download_file(
        self,
        object_name: str,
        bucket: str = "documents"
    ) -> Optional[bytes]:
        """Download file from storage."""
        backend = await self._get_backend()
        return await backend.download_file(object_name, bucket)
    
    async def delete_file(
        self,
        object_name: str,
        bucket: str = "documents"
    ) -> bool:
        """Delete file from storage."""
        backend = await self._get_backend()
        return await backend.delete_file(object_name, bucket)
    
    async def list_files(
        self,
        prefix: str = "",
        bucket: str = "documents",
        recursive: bool = True
    ) -> List[dict]:
        """List files in storage."""
        backend = await self._get_backend()
        return await backend.list_files(prefix, bucket, recursive)
    
    async def file_exists(
        self,
        object_name: str,
        bucket: str = "documents"
    ) -> bool:
        """Check if file exists."""
        backend = await self._get_backend()
        return await backend.file_exists(object_name, bucket)
    
    async def get_file_info(
        self,
        object_name: str,
        bucket: str = "documents"
    ) -> Optional[dict]:
        """Get file metadata."""
        backend = await self._get_backend()
        return await backend.get_file_info(object_name, bucket)
    
    async def health_check(self) -> dict:
        """Check storage health."""
        backend = await self._get_backend()
        healthy = await backend.health_check()
        return {
            "healthy": healthy,
            "backend": self._backend_name,
            "encryption": self._backend_name == "local"  # Local storage has built-in encryption
        }


# ==================== Singleton Instance ====================
_unified_storage: Optional[UnifiedStorageService] = None


def get_unified_storage() -> UnifiedStorageService:
    """Get singleton unified storage service."""
    global _unified_storage
    
    if _unified_storage is None:
        _unified_storage = UnifiedStorageService()
    
    return _unified_storage
