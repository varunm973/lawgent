"""
MinIO Storage Service
=====================

Self-hosted S3-compatible object storage for documents.
Run MinIO with: docker run -p 9000:9000 -p 9001:9001 minio/minio server /data --console-address ":9001"
"""

import os
import io
import logging
from typing import Optional, BinaryIO, List
from datetime import timedelta

from minio import Minio
from minio.error import S3Error

logger = logging.getLogger(__name__)


class MinIOStorageService:
    """
    MinIO object storage service.
    
    S3-compatible, self-hosted storage for documents.
    Supports encryption, versioning, and lifecycle policies.
    """
    
    def __init__(
        self,
        endpoint: str = None,
        access_key: str = None,
        secret_key: str = None,
        bucket: str = None,
        secure: bool = False,
        region: str = "us-east-1"
    ):
        """
        Initialize MinIO client.
        
        Args:
            endpoint: MinIO server endpoint (host:port)
            access_key: MinIO access key
            secret_key: MinIO secret key
            bucket: Default bucket name
            secure: Use HTTPS
            region: AWS region (for compatibility)
        """
        self.endpoint = endpoint or os.getenv("MINIO_ENDPOINT", "localhost:9000")
        self.access_key = access_key or os.getenv("MINIO_ACCESS_KEY", "minioadmin")
        self.secret_key = secret_key or os.getenv("MINIO_SECRET_KEY", "minioadmin")
        self.default_bucket = bucket or os.getenv("MINIO_BUCKET", "lawgent-documents")
        self.secure = secure if secure is not None else os.getenv("MINIO_SECURE", "false").lower() == "true"
        self.region = region or os.getenv("MINIO_REGION", "us-east-1")
        
        self._client: Optional[Minio] = None
    
    @property
    def client(self) -> Minio:
        """Get or create MinIO client."""
        if self._client is None:
            self._client = Minio(
                self.endpoint,
                access_key=self.access_key,
                secret_key=self.secret_key,
                secure=self.secure,
                region=self.region
            )
        return self._client
    
    async def ensure_bucket(self, bucket: str = None) -> bool:
        """
        Ensure bucket exists, create if not.
        
        Args:
            bucket: Bucket name (uses default if not provided)
        
        Returns:
            True if bucket exists/created
        """
        bucket = bucket or self.default_bucket
        
        try:
            if not self.client.bucket_exists(bucket):
                self.client.make_bucket(bucket, location=self.region)
                logger.info(f"Created bucket: {bucket}")
            return True
        except S3Error as e:
            logger.error(f"Failed to ensure bucket {bucket}: {e}")
            return False
    
    async def upload_file(
        self,
        file_data: BinaryIO,
        object_name: str,
        bucket: str = None,
        content_type: str = "application/octet-stream",
        metadata: dict = None
    ) -> dict:
        """
        Upload a file to MinIO.
        
        Args:
            file_data: File content (file-like object)
            object_name: Name/path in bucket
            bucket: Target bucket
            content_type: MIME type
            metadata: Custom metadata
        
        Returns:
            Upload result with etag and version
        """
        bucket = bucket or self.default_bucket
        
        try:
            await self.ensure_bucket(bucket)
            
            # Get file size
            file_data.seek(0, 2)  # Seek to end
            file_size = file_data.tell()
            file_data.seek(0)  # Seek back to start
            
            result = self.client.put_object(
                bucket,
                object_name,
                file_data,
                length=file_size,
                content_type=content_type,
                metadata=metadata
            )
            
            logger.info(f"Uploaded {object_name} to {bucket}")
            
            return {
                "success": True,
                "bucket": bucket,
                "object_name": object_name,
                "etag": result.etag,
                "version_id": result.version_id
            }
            
        except S3Error as e:
            logger.error(f"Upload failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def upload_bytes(
        self,
        data: bytes,
        object_name: str,
        bucket: str = None,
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
        bucket: str = None
    ) -> Optional[bytes]:
        """
        Download a file from MinIO.
        
        Args:
            object_name: Object path in bucket
            bucket: Source bucket
        
        Returns:
            File content as bytes
        """
        bucket = bucket or self.default_bucket
        
        try:
            response = self.client.get_object(bucket, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except S3Error as e:
            logger.error(f"Download failed: {e}")
            return None
    
    async def get_presigned_url(
        self,
        object_name: str,
        bucket: str = None,
        expires: int = 3600,
        method: str = "GET"
    ) -> Optional[str]:
        """
        Generate a presigned URL for direct access.
        
        Args:
            object_name: Object path
            bucket: Bucket name
            expires: URL expiry in seconds
            method: HTTP method (GET for download, PUT for upload)
        
        Returns:
            Presigned URL string
        """
        bucket = bucket or self.default_bucket
        
        try:
            if method == "GET":
                url = self.client.presigned_get_object(
                    bucket,
                    object_name,
                    expires=timedelta(seconds=expires)
                )
            else:
                url = self.client.presigned_put_object(
                    bucket,
                    object_name,
                    expires=timedelta(seconds=expires)
                )
            return url
        except S3Error as e:
            logger.error(f"Failed to generate presigned URL: {e}")
            return None
    
    async def delete_file(
        self,
        object_name: str,
        bucket: str = None
    ) -> bool:
        """
        Delete a file from MinIO.
        
        Args:
            object_name: Object path
            bucket: Bucket name
        
        Returns:
            True if deleted successfully
        """
        bucket = bucket or self.default_bucket
        
        try:
            self.client.remove_object(bucket, object_name)
            logger.info(f"Deleted {object_name} from {bucket}")
            return True
        except S3Error as e:
            logger.error(f"Delete failed: {e}")
            return False
    
    async def list_files(
        self,
        prefix: str = "",
        bucket: str = None,
        recursive: bool = True
    ) -> List[dict]:
        """
        List files in bucket.
        
        Args:
            prefix: Filter by prefix/folder
            bucket: Bucket name
            recursive: Include nested objects
        
        Returns:
            List of object info dicts
        """
        bucket = bucket or self.default_bucket
        
        try:
            objects = self.client.list_objects(
                bucket,
                prefix=prefix,
                recursive=recursive
            )
            
            return [
                {
                    "name": obj.object_name,
                    "size": obj.size,
                    "last_modified": obj.last_modified.isoformat() if obj.last_modified else None,
                    "etag": obj.etag,
                    "is_dir": obj.is_dir
                }
                for obj in objects
            ]
        except S3Error as e:
            logger.error(f"List failed: {e}")
            return []
    
    async def file_exists(
        self,
        object_name: str,
        bucket: str = None
    ) -> bool:
        """Check if file exists."""
        bucket = bucket or self.default_bucket
        
        try:
            self.client.stat_object(bucket, object_name)
            return True
        except S3Error:
            return False
    
    async def get_file_info(
        self,
        object_name: str,
        bucket: str = None
    ) -> Optional[dict]:
        """Get file metadata."""
        bucket = bucket or self.default_bucket
        
        try:
            stat = self.client.stat_object(bucket, object_name)
            return {
                "name": stat.object_name,
                "size": stat.size,
                "etag": stat.etag,
                "content_type": stat.content_type,
                "last_modified": stat.last_modified.isoformat() if stat.last_modified else None,
                "metadata": dict(stat.metadata) if stat.metadata else {}
            }
        except S3Error as e:
            logger.error(f"Stat failed: {e}")
            return None
    
    async def copy_file(
        self,
        source_object: str,
        dest_object: str,
        source_bucket: str = None,
        dest_bucket: str = None
    ) -> bool:
        """Copy file within/between buckets."""
        source_bucket = source_bucket or self.default_bucket
        dest_bucket = dest_bucket or self.default_bucket
        
        try:
            from minio.commonconfig import CopySource
            
            self.client.copy_object(
                dest_bucket,
                dest_object,
                CopySource(source_bucket, source_object)
            )
            return True
        except S3Error as e:
            logger.error(f"Copy failed: {e}")
            return False
    
    async def health_check(self) -> bool:
        """Check MinIO connectivity."""
        try:
            self.client.list_buckets()
            return True
        except Exception as e:
            logger.error(f"MinIO health check failed: {e}")
            return False


# ==================== Singleton Instance ====================
_storage_service: Optional[MinIOStorageService] = None

def get_storage_service() -> MinIOStorageService:
    """Get singleton storage service instance."""
    global _storage_service
    
    if _storage_service is None:
        _storage_service = MinIOStorageService()
    
    return _storage_service
