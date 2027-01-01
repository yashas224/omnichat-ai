import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from omnichat_ai.backend.dto import (LoginRequest, SignUpRequest,
                                     UserSessionRequest)
from omnichat_ai.backend.model.model import Attachment, User, UserSession
from omnichat_ai.backend.repositories.user_repository import userRepoDependency
from omnichat_ai.backend.repositories.user_session_repository import \
    userSessionRepoDependency
from omnichat_ai.backend.util.util import hash_password, verify_password
from omnichat_ai.backend.service.upload_service import upload_depedency
from omnichat_ai.backend.repositories.attachment_repository import attachmentRepoDependency


class UserSessionService:
    def __init__(
        self, userSessonRepo: userSessionRepoDependency, userRepo: userRepoDependency,
        uploadDepedency: upload_depedency
        ,attachment_repo: attachmentRepoDependency
    ):
        self.userSessionRepo = userSessonRepo
        self.userRepo = userRepo
        self.uploadDepedency=uploadDepedency
        self.attachment_repo=attachment_repo

    def get_all_user_sessions(self, user_id: str,agent_flow: str):
        user: User = self.userRepo.get_by_userid(user_id=user_id)
        sessions: list[UserSession] = self.userSessionRepo.get_by_userid(
            user_id=user.id,
            agent_flow=agent_flow
        )
        return sessions

    def get_user_session(self, user_id: str, session_id: uuid.UUID,agent_flow: str):
        if self.verify_session(user_id,session_id,agent_flow):
            session: UserSession = self.userSessionRepo.get_by_sessionid(
                session_id=session_id
            )
            return session
        return None

    def verify_session(self, user_id: str, session_id: uuid.UUID, agent_flow: str) -> bool:
        try:
            sessions: list[UserSession] = self.get_all_user_sessions(user_id=user_id,agent_flow=agent_flow)
            return session_id in [session.id for session in sessions]
        except Exception as ex:
            return False

    def add_user_session(self, user_id: str, session_req: UserSessionRequest):
        try:
            user: User = self.userRepo.get_by_userid(user_id=user_id)
            if user:
                return self.userSessionRepo.add(
                    UserSession(user_id=user.id, name=session_req.session_name,agent_flow=session_req.flow)
                )
        except Exception as ex:
            return None

    def delete_user_session(self, user_id: str, session_id: uuid.UUID,agent_flow: str) -> bool:
        try:
            if self.verify_session(user_id=user_id, session_id=session_id,agent_flow=agent_flow):
                session: UserSession = self.get_user_session(
                    user_id=user_id, session_id=session_id, agent_flow=agent_flow
                )
                session.is_deleted = True
                session.deleted_at = datetime.now(timezone.utc)
                return self.userSessionRepo.add(user_session=session)
        except Exception as ex:
            return False

    def set_files(self, user_id: str, session_id: uuid.UUID, file_ids: list[uuid.UUID]):
        session: UserSession = self.userSessionRepo.get_by_sessionid(session_id=session_id)
        metadata = session.session_metadata
        old_file_ids_= metadata.get("files",[])
        old_file_ids_valid= [str(file_id) for file_id in old_file_ids_ 
                            if self.uploadDepedency.user_check(file_id,user_id)
                              and self.uploadDepedency.is_usable(file_id)]
        file_ids_valid= [str(file_id) for file_id in file_ids 
                            if self.uploadDepedency.user_check(file_id,user_id)
                              and self.uploadDepedency.is_usable(file_id)]
        metadata["files"]= list(set(file_ids_valid +old_file_ids_valid))
        self.userSessionRepo.add(session)
        return file_ids_valid


    def get_session_files(self, user_id: str, session_id: uuid.UUID):
        session: UserSession = self.userSessionRepo.get_by_sessionid(session_id=session_id)
        metadata = session.session_metadata
        file_ids_valid= metadata.get("files",[])
        valid_ttachments : list[Attachment]=[self.attachment_repo.get_by_id(file_id) 
                                             for file_id in file_ids_valid
                         if self.uploadDepedency.user_check(file_id,user_id)
                            and self.uploadDepedency.is_usable(file_id) ]
        return valid_ttachments

    def delete_file(self, user_id: str, session_id: uuid.UUID, file_id: uuid.UUID):
        session: UserSession = self.userSessionRepo.get_by_sessionid(session_id=session_id)
        metadata = session.session_metadata
        file_ids_valid= metadata.get("files",[])
        metadata["files"]= [new_file_id for new_file_id in file_ids_valid if  new_file_id != str(file_id) ]
        self.userSessionRepo.add(session)
        return True
    
user_session_service_dependency = Annotated[UserSessionService, Depends()]
