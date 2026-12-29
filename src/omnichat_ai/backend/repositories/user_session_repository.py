import uuid
from typing import Annotated

from fastapi import Depends
from sqlmodel import select

from omnichat_ai.backend.database import sessionDependency
from omnichat_ai.backend.model.model import User, UserSession


class UserSessionRepo:
    def __init__(self, session: sessionDependency):
        self.session = session

    def get_by_userid(self, user_id: str, agent_flow: str) -> list[UserSession] | None:
        return self.session.exec(
            select(UserSession)
            .where(UserSession.user_id == user_id)
            .where(UserSession.agent_flow == agent_flow)
            .where(UserSession.is_deleted == False)
        ).all()

    def get_by_sessionid(self, session_id: uuid.UUID) -> list[UserSession] | None:
        return self.session.exec(
            select(UserSession)
            .where(UserSession.id == session_id)
            .where(UserSession.is_deleted == False)
        ).first()

    def add(self, user_session: UserSession) -> UserSession:
        self.session.add(user_session)
        self.session.commit()
        self.session.refresh(user_session)
        return user_session


userSessionRepoDependency = Annotated[UserSessionRepo, Depends()]
