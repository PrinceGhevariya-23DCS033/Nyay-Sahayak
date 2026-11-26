from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.ai.document_chat import chat_with_document
from app.api.v1.endpoints.auth import oauth2_scheme, decode_token

router = APIRouter()

class ChatRequest(BaseModel):
    document_id: str
    question: str

@router.post("/")
def chat(req: ChatRequest, token: str = Depends(oauth2_scheme)):
    payload = decode_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    result = chat_with_document(req.document_id, req.question, history=[])
    return result