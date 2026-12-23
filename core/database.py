import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from dotenv import load_dotenv

from core.security import hash_password

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./app.db")

engine = create_engine(
    DATABASE_URL,
    echo=False,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
)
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
    from api.v1.auth import UserRepository
    from models.user import User  

    if DATABASE_URL.startswith("postgresql"):
        with engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
            
        Base.metadata.create_all(bind=engine)
    
        newuseradmin = User(
                        email="alyssos@hotmail.com",
                        password=hash_password("1234abcd"),
                        role="ADMIN")
        db = next(get_db())
        existing = UserRepository.get_by_email(db, newuseradmin.email)
        if existing:
            print("Usuário já existe")  
        else:
            UserRepository.create(db=db, user=newuseradmin)
            return {"message": "Usuário criado com sucesso"}
        
    
    