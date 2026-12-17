from sqlalchemy.orm import Session
from models.document import Document


class DocumentRepository:

    @staticmethod
    def create(db: Session, document: Document) -> Document:
        db.add(document)
        db.commit()
        db.refresh(document)
        return document

    @staticmethod
    def get_by_id(db: Session, document_id: int) -> Document | None:
        return db.query(Document).filter(Document.id == document_id).first()

    @staticmethod
    def get_by_id_and_user(db: Session, document_id: int, user_id: int) -> Document | None:
        return (
            db.query(Document)
            .filter(Document.id == document_id, Document.user_id == user_id)
            .first()
        )

    @staticmethod
    def get_by_user(db: Session, user_id: int) -> list[Document]:
        return db.query(Document).filter(Document.user_id == user_id).all()

    @staticmethod
    def mark_processed(db: Session, document_id: int) -> None:
        document = db.query(Document).filter(Document.id == document_id).first()
        if document:
            document.is_processed = True
            db.commit()

    @staticmethod
    def delete(db: Session, document: Document) -> None:
        db.delete(document)
        db.commit()
