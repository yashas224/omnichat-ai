import os
from typing import Annotated
import uuid
from pathlib import Path
import tempfile
from pathlib import Path
from fastapi import Depends, UploadFile
from omnichat_ai.backend.dto import AttachmentResponse
from omnichat_ai.backend.model.model import Attachment, AttachmentStatus, User
from omnichat_ai.backend.repositories.attachment_repository import attachmentRepoDependency
from omnichat_ai.backend.repositories.user_repository import userRepoDependency
from omnichat_ai.agent.vector_store import ingestion
from omnichat_ai.backend.client import s3_client
from omnichat_ai.agent.vector_store import vector_store
from omnichat_ai.agent.vector_store.vector_store import delete_file_chunks

VECTOR_STORE_INGESTION_LIMIT=3
class UploadService():
    def __init__(self,attachment_repo: attachmentRepoDependency, userRepo: userRepoDependency):
        self.attachment_repo=attachment_repo
        self.userRepo=userRepo

    def upload_file(self,file:UploadFile, user_id : int):
        file_key=s3_client.add_file(file=file)
        user: User = self.userRepo.get_by_userid(user_id)

        attach  : Attachment= self.attachment_repo.add(attachment=
                                 Attachment(user_id=user.id,file_name=file.filename,s3_key=file_key))
        return attach

    def get_all_files_per_user(self, user_id : int) -> list[AttachmentResponse]:
            user: User = self.userRepo.get_by_userid(user_id)

            attachments  : Attachment =self.attachment_repo.get_by_userid(user_id=user.id)
            return [AttachmentResponse(
                file_name=attach.file_name,
                file_id=attach.id,
                status=attach.vs_ingestion_status) 
                for attach in attachments
                if not attach.is_deleted]
    
    def delete_file(self,attachment_id : uuid.UUID):
        attach=self.attachment_repo.get_by_id(attachment_id=attachment_id)
        if attach.vs_ingestion_status == AttachmentStatus.READY or attach.vs_ingestion_status == AttachmentStatus.FAILED :
            delete_file_chunks(str(attach.id))
            attach.is_deleted = True
            self.attachment_repo.add(attach)
            
            return True
        else:
            return False
            


    def is_retryable(self,attachment_id : uuid.UUID):
        attach: Attachment=self.attachment_repo.get_by_id(attachment_id=attachment_id)
        return (attach.vs_ingestion_status == AttachmentStatus.FAILED 
                and
                attach.vs_ingestion_attempts < VECTOR_STORE_INGESTION_LIMIT
                )
    
    def mark_processing(self,attachment_id : uuid.UUID):
        attach: Attachment=self.attachment_repo.get_by_id(attachment_id=attachment_id)
        attach.vs_ingestion_status = AttachmentStatus.PROCESSING
        self.attachment_repo.add(attach)

    def user_check(self,attachment_id : uuid.UUID, user_id : int):
        user: User = self.userRepo.get_by_userid(user_id)
        attach: Attachment=self.attachment_repo.get_by_id(attachment_id=attachment_id)
        return attach is not None and attach.user_id == user.id        

    def is_usable(self,attachment_id : uuid.UUID):
        attach: Attachment=self.attachment_repo.get_by_id(attachment_id=attachment_id)
        return (attach is not None
        and not attach.is_deleted
        and attach.vs_ingestion_status == AttachmentStatus.READY
        )



upload_depedency= Annotated[UploadService, Depends()]