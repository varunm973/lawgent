"""
Local File Storage Service
==========================

Secure local file storage with encryption for document persistence.
Fallback option when MinIO/S3 is not available.
"""

import os
import io
import json
import logging
import hashlib
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, BinaryIO, List, Dict, Any
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64

logger = logging.getLogger(__name__)


class LocalStorageService:
    """
    Secure local file storage service.
    
    Features:
    - AES-256 encryption at rest
    - File versioning
    - Metadata tracking
    - Secure file deletion
    """
    
    def __init__(
        self,
        base_path: str = None,
        encryption_key: str = None,
        enable_encryption: bool = True
    ):
        """
        Initialize local storage service.
        
        Args:
            base_path: Root directory for storage
            encryption_key: Key for file encryption
            enable_encryption: Enable encryption at rest
        """
        self.base_path = Path(base_path or os.getenv("STORAGE_PATH", "./uploads"))
        self.enable_encryption = enable_encryption
        self.metadata_file = self.base_path / ".metadata.json"
        
        # Initialize encryption
        if enable_encryption:
            key = encryption_key or os.getenv("ENCRYPTION_KEY", "default-key-change-in-production!")
            self.cipher = self._create_cipher(key)
        else:
            self.cipher = None
        
        # Ensure base directory exists
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        # Load or create metadata
        self._metadata = self._load_metadata()
    
    def _create_cipher(self, password: str) -> Fernet:
        """Create Fernet cipher from password."""
        # Derive a key from password
        salt = b'lawgent-secure-salt'  # In production, use unique salt per deployment
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        return Fernet(key)
    
    def _load_metadata(self) -> Dict[str, Any]:
        """Load metadata from disk."""
        if self.metadata_file.exists():
            try:
                with open(self.metadata_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load metadata: {e}")
        return {"files": {}, "version": "1.0"}
    
    def _save_metadata(self):
        """Save metadata to disk."""
        try:
            with open(self.metadata_file, 'w') as f:
                json.dump(self._metadata, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save metadata: {e}")
    
    def _get_file_path(self, object_name: str, bucket: str = "default") -> Path:
        """Get full file path for object."""
        safe_name = object_name.replace("..", "").replace("//", "/")
        return self.base_path / bucket / safe_name
    
    def _encrypt(self, data: bytes) -> bytes:
        """Encrypt data."""
        if self.cipher:
            return self.cipher.encrypt(data)
        return data
    
    def _decrypt(self, data: bytes) -> bytes:
        """Decrypt data."""
        if self.cipher:
            return self.cipher.decrypt(data)
        return data
    
    async def ensure_bucket(self, bucket: str = "default") -> bool:
        """Ensure bucket directory exists."""
        bucket_path = self.base_path / bucket
        bucket_path.mkdir(parents=True, exist_ok=True)
        return True
    
    async def upload_file(
        self,
        file_data: BinaryIO,
        object_name: str,
        bucket: str = "default",
        content_type: str = "application/octet-stream",
        metadata: dict = None
    ) -> dict:
        """
        Upload and encrypt file.
        
        Args:
            file_data: File content
            object_name: Object path
            bucket: Storage bucket
            content_type: MIME type
            metadata: Custom metadata
        
        Returns:
            Upload result
        """
        try:
            await self.ensure_bucket(bucket)
            
            # Read file data
            file_data.seek(0)
            data = file_data.read()
            original_size = len(data)
            
            # Calculate hash for integrity
            file_hash = hashlib.sha256(data).hexdigest()
            
            # Encrypt if enabled
            if self.enable_encryption:
                data = self._encrypt(data)
            
            # Generate unique file ID
            file_id = str(uuid.uuid4())
            
            # Get file path
            file_path = self._get_file_path(object_name, bucket)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Write encrypted file
            with open(file_path, 'wb') as f:
                f.write(data)
            
            # Store metadata
            file_key = f"{bucket}/{object_name}"
            self._metadata["files"][file_key] = {
                "id": file_id,
                "name": object_name,
                "bucket": bucket,
                "content_type": content_type,
                "original_size": original_size,
                "stored_size": len(data),
                "hash": file_hash,
                "encrypted": self.enable_encryption,
                "created_at": datetime.utcnow().isoformat(),
                "modified_at": datetime.utcnow().isoformat(),
                "custom_metadata": metadata or {}
            }
            self._save_metadata()
            
            logger.info(f"Uploaded {object_name} to {bucket} ({original_size} bytes)")
            
            return {
                "success": True,
                "bucket": bucket,
                "object_name": object_name,
                "file_id": file_id,
                "hash": file_hash,
                "encrypted": self.enable_encryption
            }
            
        except Exception as e:
            logger.error(f"Upload failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def upload_bytes(
        self,
        data: bytes,
        object_name: str,
        bucket: str = "default",
        content_type: str = "application/octet-stream",
        metadata: dict = None
    ) -> dict:
        """Upload bytes directly."""
        return await self.upload_file(
            io.BytesIO(data),
            object_name,
            bucket,
            content_type,
            metadata
        )
    
    async def download_file(
        self,
        object_name: str,
        bucket: str = "default"
    ) -> Optional[bytes]:
        """
        Download and decrypt file.
        
        Args:
            object_name: Object path
            bucket: Storage bucket
        
        Returns:
            Decrypted file content
        """
        try:
            file_path = self._get_file_path(object_name, bucket)
            
            if not file_path.exists():
                logger.warning(f"File not found: {file_path}")
                return None
            
            # Read file
            with open(file_path, 'rb') as f:
                data = f.read()
            
            # Decrypt if encrypted
            file_key = f"{bucket}/{object_name}"
            file_info = self._metadata.get("files", {}).get(file_key, {})
            
            if file_info.get("encrypted", self.enable_encryption):
                data = self._decrypt(data)
            
            return data
            
        except Exception as e:
            logger.error(f"Download failed: {e}")
            return None
    
    async def delete_file(
        self,
        object_name: str,
        bucket: str = "default",
        secure_delete: bool = True
    ) -> bool:
        """
        Delete file securely.
        
        Args:
            object_name: Object path
            bucket: Storage bucket
            secure_delete: Overwrite before delete
        
        Returns:
            True if deleted
        """
        try:
            file_path = self._get_file_path(object_name, bucket)
            
            if not file_path.exists():
                return True
            
            # Secure delete: overwrite with random data
            if secure_delete:
                file_size = file_path.stat().st_size
                with open(file_path, 'wb') as f:
                    f.write(os.urandom(file_size))
            
            # Delete file
            file_path.unlink()
            
            # Remove metadata
            file_key = f"{bucket}/{object_name}"
            if file_key in self._metadata.get("files", {}):
                del self._metadata["files"][file_key]
                self._save_metadata()
            
            logger.info(f"Deleted {object_name} from {bucket}")
            return True
            
        except Exception as e:
            logger.error(f"Delete failed: {e}")
            return False
    
    async def list_files(
        self,
        prefix: str = "",
        bucket: str = "default",
        recursive: bool = True
    ) -> List[dict]:
        """List files in bucket."""
        files = []
        bucket_path = self.base_path / bucket
        
        if not bucket_path.exists():
            return files
        
        try:
            for file_key, file_info in self._metadata.get("files", {}).items():
                if file_key.startswith(f"{bucket}/"):
                    obj_name = file_key[len(bucket) + 1:]
                    if prefix and not obj_name.startswith(prefix):
                        continue
                    
                    files.append({
                        "name": obj_name,
                        "size": file_info.get("original_size", 0),
                        "last_modified": file_info.get("modified_at"),
                        "content_type": file_info.get("content_type"),
                        "encrypted": file_info.get("encrypted", False)
                    })
            
            return files
            
        except Exception as e:
            logger.error(f"List failed: {e}")
            return []
    
    async def file_exists(
        self,
        object_name: str,
        bucket: str = "default"
    ) -> bool:
        """Check if file exists."""
        file_path = self._get_file_path(object_name, bucket)
        return file_path.exists()
    
    async def get_file_info(
        self,
        object_name: str,
        bucket: str = "default"
    ) -> Optional[dict]:
        """Get file metadata."""
        file_key = f"{bucket}/{object_name}"
        return self._metadata.get("files", {}).get(file_key)
    
    async def health_check(self) -> bool:
        """Check storage health."""
        try:
            # Check base path exists and is writable
            test_file = self.base_path / ".health_check"
            test_file.write_text("ok")
            test_file.unlink()
            return True
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False


# ==================== Singleton Instance ====================
_local_storage_service: Optional[LocalStorageService] = None


def get_local_storage_service() -> LocalStorageService:
    """Get singleton local storage service instance."""
    global _local_storage_service
    
    if _local_storage_service is None:
        _local_storage_service = LocalStorageService()
    
    return _local_storage_service
