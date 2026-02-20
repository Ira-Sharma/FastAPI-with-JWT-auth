import re
from pydantic import BaseModel, EmailStr, field_validator


# Base fields shared by multiple schemas
class UserBase(BaseModel):
    password: str
    name: str
    email: EmailStr


class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        if not v or not v.strip():
            raise ValueError("Password cannot be empty")
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Must contain one uppercase letter")
        if not re.search(r"[a-z]", v):
            raise ValueError("Must contain one lowercase letter")
        if not re.search(r"[\W_]", v):
            raise ValueError("Must contain one special character")
        return v

    


# Used when updating a user (PUT request)
class UserUpdate(BaseModel):
    name: str | None = None
    email: EmailStr | None = None


# Used for responses (what the API returns)
class User(UserBase):
    id: int

    model_config = {
        "from_attributes": True
    }

class UserLogin(BaseModel):
    email: EmailStr
    password: str
