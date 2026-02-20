from sqlalchemy import Column, DateTime, Integer, String, Boolean, func
from sqlalchemy.orm import validates
from app.database import Base
import re



class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String, unique=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)

    # timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now(), nullable=False)


    @validates('name', 'email', 'password')
    def validate_not_empty(self, key, value):
        if not value or not value.strip():
            raise ValueError(f"{key.capitalize()} cannot be empty or null")
        if key == "password":
            if len(value) < 8:
                raise ValueError("Password must be at least 8 characters")
            if not re.search(r"[A-Z]", value):
                raise ValueError("Password must contain at least one uppercase letter")
            if not re.search(r"[a-z]", value):
                raise ValueError("Password must contain at least one lowercase letter")
            if not re.search(r"[\W_]", value):
                raise ValueError("Password must contain at least one special character")
        return value
