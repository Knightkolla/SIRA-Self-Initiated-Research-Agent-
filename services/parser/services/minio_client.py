"""
MinIO client for storing PDFs and parsed results
"""
from minio import Minio
from minio.error import S3Error
import structlog
import json
from io import BytesIO
from typing import Optional

from core.config import settings

logger = structlog.get_logger()


class MinIOClient:
    """Client for MinIO object storage"""
    
    def __init__(self):
        # Parse MinIO URL (remove http:// prefix)
        endpoint = settings.MINIO_URL.replace("http://", "").replace("https://", "")
        
        self.client = Minio(
            endpoint,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_URL.startswith("https"),
        )
        self.pdf_bucket = settings.MINIO_BUCKET_PDFS
        self.parsed_bucket = settings.MINIO_BUCKET_PARSED
    
    async def ensure_buckets(self):
        """Create buckets if they don't exist"""
        for bucket in [self.pdf_bucket, self.parsed_bucket]:
            try:
                if not self.client.bucket_exists(bucket):
                    self.client.make_bucket(bucket)
                    logger.info(f"Created bucket: {bucket}")
            except S3Error as e:
                logger.error(f"Failed to create bucket {bucket}", error=str(e))
                raise
    
    def upload_pdf(self, paper_id: str, pdf_data: bytes) -> str:
        """
        Upload PDF to MinIO
        
        Returns:
            Object path in MinIO
        """
        object_name = f"{paper_id}.pdf"
        
        try:
            self.client.put_object(
                self.pdf_bucket,
                object_name,
                BytesIO(pdf_data),
                length=len(pdf_data),
                content_type="application/pdf",
            )
            logger.info(f"Uploaded PDF: {object_name}")
            return f"{self.pdf_bucket}/{object_name}"
        except S3Error as e:
            logger.error(f"Failed to upload PDF", paper_id=paper_id, error=str(e))
            raise
    
    def download_pdf(self, paper_id: str) -> Optional[bytes]:
        """Download PDF from MinIO"""
        object_name = f"{paper_id}.pdf"
        
        try:
            response = self.client.get_object(self.pdf_bucket, object_name)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except S3Error as e:
            if e.code == "NoSuchKey":
                return None
            logger.error(f"Failed to download PDF", paper_id=paper_id, error=str(e))
            raise
    
    def upload_parsed_result(self, paper_id: str, parsed_data: dict) -> str:
        """
        Upload parsed result as JSON
        
        Returns:
            Object path in MinIO
        """
        object_name = f"{paper_id}.json"
        json_bytes = json.dumps(parsed_data, indent=2, default=str).encode("utf-8")
        
        try:
            self.client.put_object(
                self.parsed_bucket,
                object_name,
                BytesIO(json_bytes),
                length=len(json_bytes),
                content_type="application/json",
            )
            logger.info(f"Uploaded parsed result: {object_name}")
            return f"{self.parsed_bucket}/{object_name}"
        except S3Error as e:
            logger.error(f"Failed to upload parsed result", paper_id=paper_id, error=str(e))
            raise
    
    def get_parsed_result(self, paper_id: str) -> Optional[dict]:
        """Get parsed result from MinIO"""
        object_name = f"{paper_id}.json"
        
        try:
            response = self.client.get_object(self.parsed_bucket, object_name)
            data = json.loads(response.read().decode("utf-8"))
            response.close()
            response.release_conn()
            return data
        except S3Error as e:
            if e.code == "NoSuchKey":
                return None
            logger.error(f"Failed to get parsed result", paper_id=paper_id, error=str(e))
            raise


# Singleton instance
minio_client = MinIOClient()
