from fastapi import APIRouter

from app.controllers import users

api_router = APIRouter(prefix="/api")

api_router.include_router(users.router, tags=["Users"], prefix="/users")