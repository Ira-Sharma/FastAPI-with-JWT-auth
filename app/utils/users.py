from sqlalchemy.orm import Session
from app.models.users import User
from app.schemas.users import UserCreate, UserUpdate
from app.utils.security import hash_password, verify_password


def create_user(db: Session, user: UserCreate):
    user_data = user.model_dump()
    user_data["password"] = hash_password(user_data["password"])

    db_user = User(**user_data)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user



def get_users(db: Session, skip: int = 0, limit: int = 100):
    return db.query(User).offset(skip).limit(limit).all()


def get_user(db: Session, user_id: int):
    return db.query(User).filter(User.id == user_id).first()



def update_user(db: Session, user_id: int, user: UserUpdate):
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        return None

    for key, value in user.model_dump(exclude_unset=True).items():
        if key == "password":
            value = hash_password(value)  # hash the new password
        setattr(db_user, key, value)

    db.commit()
    db.refresh(db_user)
    return db_user


def delete_user(db: Session, user_id: int, hard: bool = False):
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        return None

    if hard:
        db.delete(db_user)  # permanent delete
    else:
        db_user.is_active = False  # soft delete
    db.commit()
    return db_user



def authenticate_user(db: Session, email: str, password: str):
    user = db.query(User).filter(User.email == email).first()
    if not user:
        return None
    if not verify_password(password, user.password):
        return None
    return user




