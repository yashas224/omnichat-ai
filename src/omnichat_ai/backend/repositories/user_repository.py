from typing import Annotated

from fastapi import Depends
from sqlmodel import select

from omnichat_ai.backend.database import sessionDependency
from omnichat_ai.backend.model.model import User


class UserRepo:
    def __init__(self, session: sessionDependency):
        self.session = session

    def get_by_userid(self, user_id: str) -> User | None:
        return self.session.exec(select(User).where(User.user_id == user_id)).first()

    def add(self, user: User) -> User:
        self.session.add(user)
        self.session.commit()
        self.session.refresh(user)
        return user


userRepoDependency = Annotated[UserRepo, Depends()]
