import os
from typing import Annotated
import uuid
from pathlib import Path

from fastapi import Depends, UploadFile
from omnichat_ai.backend.dto import AttachmentResponse
from omnichat_ai.backend.model.model import Attachment, User
from omnichat_ai.backend.repositories.attachment_repository import attachmentRepoDependency
from omnichat_ai.backend.repositories.user_repository import userRepoDependency

from omnichat_ai.backend.client import s3_client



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
            return [AttachmentResponse(file_name=attach.file_name,file_id=attach.id) for attach in attachments]


upload_depedency= Annotated[UploadService, Depends()]