from fastapi import APIRouter

from app.controllers import math_agent, math_agent_graph, openai_chat, smart_agent, structured_agent, users, news_agent


api_router = APIRouter(prefix="/api")

api_router.include_router(users.router, tags=["Users"], prefix="/users")

api_router.include_router(openai_chat.router, prefix="/openai")

api_router.include_router(structured_agent.router)
api_router.include_router(news_agent.router)
api_router.include_router(math_agent.router)
api_router.include_router(smart_agent.router)
api_router.include_router(math_agent_graph.router)