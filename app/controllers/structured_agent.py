import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from enum import Enum

from langchain_openai import ChatOpenAI
from app.database import SessionLocal
from app.models.openai_chat import Conversation


router = APIRouter()


# -------------------------
# ENUM
# -------------------------
class ActionEnum(str, Enum):
    read = "read"
    write = "write"
    summarize = "summarize"


# -------------------------
# Structured Output Schema
# -------------------------
class SummaryOutput(BaseModel):
    summary: str = Field(description="Summarized conversation")
    confidence: float = Field(description="Confidence score between 0 and 1")


# -------------------------
# Keywords Output Schema
# -------------------------
class KeywordsOutput(BaseModel):
    keywords: list[str] = Field(description="Important keywords from conversation")
    confidence: float = Field(description="Confidence score between 0 and 1")

# -------------------------
# Request Schema
# -------------------------
class AgentRequest(BaseModel):
    conv_id: str


# -------------------------
# LLM Setup
# -------------------------
llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0
)

summary_llm = llm.with_structured_output(SummaryOutput)
keywords_llm = llm.with_structured_output(KeywordsOutput)


# -------------------------
# Route
# -------------------------
@router.post("/agent/summary")
def summarize_conversation(request: AgentRequest):

    db = SessionLocal()

    try:
        conversation = db.query(Conversation).filter(
            Conversation.id == request.conv_id
        ).first()

        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")

        messages = conversation.messages

        if not messages:
            raise HTTPException(status_code=404, detail="No messages found")

        conversation_text = "\n".join(
            [f"{msg.role}: {msg.content}" for msg in messages]
        )

        result = summary_llm.invoke(
            f"""
            Summarize the following conversation clearly and concisely.

            Conversation:
            {conversation_text}
            """
        )

        return result.model_dump()

    finally:
        db.close()
        
@router.post("/agent/keywords")
def extract_keywords(request: AgentRequest):

    db = SessionLocal()

    try:
        conversation = db.query(Conversation).filter(
            Conversation.id == request.conv_id
        ).first()

        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")

        messages = conversation.messages

        if not messages:
            raise HTTPException(status_code=404, detail="No messages found")

        conversation_text = "\n".join(
            [f"{msg.role}: {msg.content}" for msg in messages]
        )

        result = keywords_llm.invoke(
            f"""
            Extract the most important keywords from this conversation.
            Return 7 concise keywords.

            Conversation:
            {conversation_text}
            """
        )

        return result.model_dump()

    finally:
        db.close()