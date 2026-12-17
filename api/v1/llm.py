from fastapi import APIRouter, Depends, HTTPException
from core.deps import get_current_user
from core.ia import llmcall

router = APIRouter(prefix="/llm", tags=["llm"])


@router.post("/llm")
def llm(prompt: str, user = Depends(get_current_user)):
    resposta = llmcall(prompt)
    return {
        "response": resposta
    }