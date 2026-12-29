from typing import Annotated

from fastapi import Depends
from sqlmodel import select

from omnichat_ai.backend.database import sessionDependency
from omnichat_ai.backend.model.model import Attachment
import uuid

class AttachmentRepository:
    def __init__(self, session: sessionDependency):
        self.session = session

    def get_by_id(self, attachment_id: uuid.UUID) -> Attachment | None:
        return self.session.get(Attachment, attachment_id)

    def get_by_userid(self, user_id: int) -> list[Attachment]:
        return list(
            self.session.exec(
                select(Attachment).where(Attachment.user_id == user_id)
            ).all()
        )

    def add(self, attachment: Attachment) -> Attachment:
        self.session.add(attachment)
        self.session.commit()
        self.session.refresh(attachment)
        return attachment


attachmentRepoDependency = Annotated[AttachmentRepository, Depends()]
