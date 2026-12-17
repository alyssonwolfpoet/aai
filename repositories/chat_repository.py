from sqlalchemy.orm import Session
from models.chat import Conversation, Message


class ChatRepository:

    # --- Conversations ---

    @staticmethod
    def create_conversation(db: Session, user_id: int, title: str = "Nova conversa") -> Conversation:
        conversation = Conversation(user_id=user_id, title=title)
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return conversation

    @staticmethod
    def get_conversation(db: Session, conversation_id: int, user_id: int) -> Conversation | None:
        return (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id, Conversation.user_id == user_id)
            .first()
        )

    @staticmethod
    def get_conversations_by_user(db: Session, user_id: int) -> list[Conversation]:
        return (
            db.query(Conversation)
            .filter(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
            .all()
        )

    @staticmethod
    def update_title(db: Session, conversation: Conversation, title: str) -> None:
        conversation.title = title
        db.commit()

    @staticmethod
    def delete_conversation(db: Session, conversation: Conversation) -> None:
        db.delete(conversation)
        db.commit()

    # --- Messages ---

    @staticmethod
    def add_message(
        db: Session, conversation_id: int, role: str, content: str
    ) -> Message:
        message = Message(
            conversation_id=conversation_id, role=role, content=content
        )
        db.add(message)
        db.commit()
        db.refresh(message)
        return message

    @staticmethod
    def get_messages(db: Session, conversation_id: int) -> list[Message]:
        return (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
            .all()
        )
