
from pathlib import Path
import tempfile
import uuid

from sqlmodel import Session
from omnichat_ai.agent.vector_store import ingestion
from omnichat_ai.backend.client import s3_client
from omnichat_ai.backend.database import engine
from omnichat_ai.backend.model.model import AttachmentStatus
from omnichat_ai.backend.repositories.attachment_repository import AttachmentRepository
from omnichat_ai.backend.service.upload_service import VECTOR_STORE_INGESTION_LIMIT
def vector_db_ingest(attachment_id: uuid.UUID):
    with Session(engine) as session:
        attachment_repo = AttachmentRepository(session=session)
        attach = attachment_repo.get_by_id(attachment_id=attachment_id)
        if attach.vs_ingestion_attempts >= VECTOR_STORE_INGESTION_LIMIT:
            attach.vs_ingestion_status = AttachmentStatus.FAILED
        elif attach.is_deleted:
            pass
        else:
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    # 1. download from S3 to disk
                    path = str(Path(tmp) / Path(attach.s3_key).name)
                    s3_client.download_file(attach.s3_key, path)

                    ingestion.ingest_pdf_document(
                        path=path,
                        user_id=str(attach.user_id),
                        file_id=str(attach.id),
                        file_name=attach.file_name,
                    )
                    attach.vs_ingestion_status = AttachmentStatus.READY
                except Exception as ex:
                    attach.vs_ingestion_status = AttachmentStatus.FAILED
                    attach.vs_ingestion_attempts = attach.vs_ingestion_attempts + 1

        attachment_repo.add(attach)