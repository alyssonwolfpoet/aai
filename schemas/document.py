from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional


class DocumentBase(BaseModel):
    filename: str
    original_filename: str
    content_type: str
    file_size: int


class DocumentCreate(DocumentBase):
    file_path: str


class DocumentResponse(DocumentBase):
    id: int
    user_id: int
    upload_date: datetime
    is_processed: bool

    model_config = ConfigDict(from_attributes=True)


class DocumentList(BaseModel):
    id: int
    filename: str
    original_filename: str
    content_type: str
    file_size: int
    upload_date: datetime
    is_processed: bool

    model_config = ConfigDict(from_attributes=True)


class DocumentDelete(BaseModel):
    message: str


class RAGQuery(BaseModel):
    question: str
    document_id: Optional[int] = None


class RAGResponse(BaseModel):
    answer: str
    sources: list[dict] = []
