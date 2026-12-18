import asyncio
import sys

# Fix para psycopg3 no Windows com Python 3.12+
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from core.database import engine, Base, init_db, DATABASE_URL
from core.rag import init_vectorstore_table
from api.v1 import auth, users, admin, llm, documents, chat


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_db()
    if DATABASE_URL.startswith("postgresql"):
        init_vectorstore_table(vector_size=768)
    yield
    # Shutdown
    engine.dispose()


app = FastAPI(title="Auxiliador de Alunos com IA", lifespan=lifespan)

# CORS para permitir frontend Next.js (localhost:3000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(llm.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")