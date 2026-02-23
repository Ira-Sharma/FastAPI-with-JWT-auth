from fastapi import APIRouter

from app.controllers import openai_chat, users


api_router = APIRouter(prefix="/api")

api_router.include_router(users.router, tags=["Users"], prefix="/users")

api_router.include_router(openai_chat.router, prefix="/openai")
