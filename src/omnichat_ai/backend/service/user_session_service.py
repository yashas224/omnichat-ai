import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from omnichat_ai.backend.dto import (LoginRequest, SignUpRequest,
                                     UserSessionRequest)
from omnichat_ai.backend.model.model import User, UserSession
from omnichat_ai.backend.repositories.user_repository import userRepoDependency
from omnichat_ai.backend.repositories.user_session_repository import \
    userSessionRepoDependency
from omnichat_ai.backend.util.util import hash_password, verify_password


class UserSessionService:
    def __init__(
        self, userSessonRepo: userSessionRepoDependency, userRepo: userRepoDependency
    ):
        self.userSessionRepo = userSessonRepo
        self.userRepo = userRepo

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


user_session_service_dependency = Annotated[UserSessionService, Depends()]
