from typing import Annotated

from fastapi import Depends
from langgraph.checkpoint.memory import InMemorySaver
from sqlmodel import Session, SQLModel, create_engine

checkpointer = InMemorySaver()

postgres_url = "postgresql+psycopg://omnichat:omnichat@localhost:5432/omnichat"
engine = create_engine(postgres_url)


def create_db_and_tables():
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
    session.close()


sessionDependency = Annotated[Session, Depends(get_session)]
