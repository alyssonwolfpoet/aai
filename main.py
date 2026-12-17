from fastapi import FastAPI
from core.database import engine, Base, init_db
from api.v1 import auth, users, admin, llm #documents, chat

init_db()

app = FastAPI(title="Auxiliador de Alunos com IA")

app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(llm.router, prefix="/api/v1")
#app.include_router(documents.router, prefix="/api/v1")
#app.include_router(chat.router, prefix="/api/v1")