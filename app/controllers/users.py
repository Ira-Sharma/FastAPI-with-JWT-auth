from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.schemas.users import User, UserCreate, UserLogin, UserUpdate
from app.utils import users
from app.utils.auth import get_current_user
from app.utils.security import create_access_token


router = APIRouter()

@router.post("/", response_model=User)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    return users.create_user(db, user)


# @router.get("/", response_model=List[User])
# def read_users(request: Request, skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    
#     if not request.headers.get("Auth"):
#         return {}
    
#     return users.get_users(db, skip, limit)
# @router.get("/")
# def read_users(request: Request):
#     user = request.state.user
#     return {"user": user}

# @router.get("/", response_model=List[User])
# def read_users(
#     skip: int = 0,
#     limit: int = 100,
#     db: Session = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     return users.get_users(db, skip, limit)


@router.get("/", response_model=List[User])
def read_users(
    request: Request,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    current_user = request.state.user

    # Correct key for user ID
    user_id = current_user.get("sub")
    print("Request made by user ID:", user_id)

    return users.get_users(db, skip, limit)


@router.get("/{user_id}", response_model=User)
def read_user(user_id: int, db: Session = Depends(get_db)):
    user = users.get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.put("/{user_id}", response_model=User)
def update_user(user_id: int, user: UserUpdate, db: Session = Depends(get_db)):
    updated_user = users.update_user(db, user_id, user)
    if not updated_user:
        raise HTTPException(status_code=404, detail="User not found")
    return updated_user


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    deleted_user = users.delete_user(db, user_id)
    if not deleted_user:
        raise HTTPException(status_code=404, detail="User not found")
    
# @router.post("/login")
# def login(user: UserLogin, db: Session = Depends(get_db)):
#     db_user = users.authenticate_user(db, user.email, user.password)

#     if not db_user:
#         raise HTTPException(status_code=401, detail="Invalid email or password")

#     return {
#         "message": "Login successful",
#         "user_id": db_user.id
#     }
    
    
@router.post("/login")
def login(user: UserLogin, db: Session = Depends(get_db)):
    db_user = users.authenticate_user(db, user.email, user.password)

    if not db_user:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    access_token = create_access_token(db_user)

    return {
        "access_token": access_token,
        "token_type": "bearer"
        
    }
    
# @router.post("/login")
# def login(user_data: LoginSchema, db: Session = Depends(get_db)):

#     user = authenticate_user(db, user_data.email, user_data.password)
#     if not user:
#         raise HTTPException(status_code=401, detail="Invalid credentials")

#     access_token = create_access_token(
#         data={"sub": str(user.id)}
#     )

#     return {
#         "access_token": access_token,
#         "token_type": "bearer"
#     }


# @router.get("/users/me")
# def read_users_me(current_user: User = Depends(get_current_user)):
#     return current_user
