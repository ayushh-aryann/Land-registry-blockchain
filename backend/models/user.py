from datetime import datetime
from sqlalchemy import Column, DateTime, Integer, String

from .database import Base


class User(Base):
    __tablename__ = "users"

    id            = Column(Integer, primary_key=True, index=True)
    username      = Column(String(64), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)
    role          = Column(String(32), nullable=False, default="citizen")  # citizen|registrar|auditor|admin
    did           = Column(String(128), nullable=False)
    created_at    = Column(DateTime, default=datetime.utcnow)

    def to_public(self):
        return {
            "id": self.id,
            "username": self.username,
            "role": self.role,
            "did": self.did,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
