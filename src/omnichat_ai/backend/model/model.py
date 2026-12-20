from sqlmodel import SQLModel,Field


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    user_id: str = Field(index=True,unique=True)
    hashed_password: str