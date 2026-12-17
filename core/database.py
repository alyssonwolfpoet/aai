import os
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./app.db")

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Cria todas as tabelas e, se for PostgreSQL, habilita a extensão pgvector."""
    from models import document, chat  # noqa: F401  garante que os modelos sejam registrados

    # if DATABASE_URL.startswith("postgresql"):
    #     with engine.connect() as conn:
    #         conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    #         conn.commit()

    Base.metadata.create_all(bind=engine)