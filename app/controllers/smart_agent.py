import os
import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from langchain_openai import ChatOpenAI
from langchain_community.tools import DuckDuckGoSearchRun
from langchain.tools import tool
from langchain.agents import create_agent

from app.controllers.math_agent import add, subtract, multiply, divide
from app.utils.auth import get_current_user
from app.database import get_db
from app.models.openai_chat import Conversation, Message


router = APIRouter()


# ─── Schemas ──────────────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str
    conv_id: str | None = None
    type: str | None = "news_math"


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    created_at: str

    class Config:
        from_attributes = True


class ConversationSummary(BaseModel):
    id: str
    type: str
    title: str
    created_at: str
    message_count: int


class ConversationDetail(BaseModel):
    id: str
    type: str
    title: str
    created_at: str
    messages: List[MessageOut]


# ─── LLM ──────────────────────────────────────────────────────────────────────
llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0,
    streaming=True
)

search_tool = DuckDuckGoSearchRun()

agent = create_agent(
    model=llm,
    tools=[search_tool, add, subtract, multiply, divide],
    system_prompt="""
You are a smart assistant with two capabilities:

1. **Math**: Use the add, subtract, multiply, divide tools for any calculations.
2. **News**: Use the web search tool to find latest news on any topic.

Decide which tools to use based on the user's message.

For MATH responses, use this format:
## 🧮 Math Result
### Steps
- Step 1: description $expression$
- Step 2: description $expression$
### Result
**Answer: {result}**
### Confidence
Confidence % and why.

Rules for math:
- Always wrap math in $ $ like $2 + 3 = 5$
- Use $\\times$ for multiplication, $\\div$ for division
- Always use tools for every calculation, never compute mentally

For NEWS responses, use this format:
## 📰 Latest News: {topic}
### Summary
3-5 sentence summary.
### 🔑 Key Highlights
- **Point 1**: detail
- **Point 2**: detail
- **Point 3**: detail
### 📊 Confidence
Confidence % and why.

Rules for news:
- Always search before answering
- Always use markdown formatting

If the message is neither math nor news, politely say you only handle math and news topics.
"""
)


# ─── Helper ───────────────────────────────────────────────────────────────────
def _make_title(messages: list) -> str:
    first = next((m for m in messages if m.role == "user"), None)
    if not first:
        return "New conversation"
    return first.content[:60] + ("…" if len(first.content) > 60 else "")


# ─── GET /agent/conversations ─────────────────────────────────────────────────
@router.get("/agent/conversations", response_model=List[ConversationSummary])
def list_conversations(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    convs = (
        db.query(Conversation)
        .filter(
            Conversation.user_id == current_user.id,
            Conversation.type == "news_math",
        )
        .order_by(Conversation.created_at.desc())
        .all()
    )

    result = []
    for conv in convs:
        msgs = (
            db.query(Message)
            .filter(Message.conversation_id == conv.id)
            .order_by(Message.created_at.asc())
            .all()
        )
        result.append(ConversationSummary(
            id=conv.id,
            type=conv.type,
            title=_make_title(msgs),
            created_at=str(conv.created_at),
            message_count=len(msgs),
        ))
    return result


# ─── GET /agent/conversations/{conv_id} ──────────────────────────────────────
@router.get("/agent/conversations/{conv_id}", response_model=ConversationDetail)
def get_conversation(
    conv_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conv_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conv_id)
        .order_by(Message.created_at.asc())
        .all()
    )

    return ConversationDetail(
        id=conv.id,
        type=conv.type or "news_math",
        title=_make_title(msgs),
        created_at=str(conv.created_at),
        messages=[
            MessageOut(id=str(m.id), role=m.role, content=m.content, created_at=str(m.created_at))
            for m in msgs
        ],
    )


# ─── DELETE /agent/conversations/{conv_id} ────────────────────────────────────
@router.delete("/agent/conversations/{conv_id}")
def delete_conversation(
    conv_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conv_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    db.delete(conv)
    db.commit()
    return {"success": True}


# ─── POST /agent/chat/stream ──────────────────────────────────────────────────
@router.post("/agent/chat/stream")
async def stream_chat(request: ChatRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user)):

    # ── 1. Get or create conversation ─────────────────────────────────────────
    conv_id      = request.conv_id
    conversation = None

    if conv_id:
        conversation = (
            db.query(Conversation)
            .filter(
                Conversation.id == conv_id,
                Conversation.user_id == current_user.id,
            )
            .first()
        )

    if not conversation:
        conv_id      = str(uuid.uuid4())
        conversation = Conversation(id=conv_id, user_id=current_user.id, type="news_math")
        db.add(conversation)
        db.commit()

    # ── 2. Save user message ───────────────────────────────────────────────────
    db.add(Message(conversation_id=conv_id, role="user", content=request.message))
    db.commit()

    # ── 3. Load full history ───────────────────────────────────────────────────
    history = (
        db.query(Message)
        .filter(Message.conversation_id == conv_id)
        .order_by(Message.created_at.asc())
        .all()
    )
    formatted_history = [{"role": m.role, "content": m.content} for m in history]

    async def event_generator():
        yield f"event: conversation\ndata: {conv_id}\n\n"
        yield "event: status\ndata: 🔍 Thinking...\n\n"

        full_response = ""

        async for chunk in agent.astream(
            {"messages": formatted_history},
            stream_mode="messages"
        ):
            message_chunk, metadata = chunk
            node = metadata.get("langgraph_node")

            # Show which tool is being used
            if node == "tools":
                if hasattr(message_chunk, "name"):
                    tool_name = message_chunk.name
                    if tool_name == "duckduckgo_search":
                        yield "event: status\ndata: 🌐 Searching the web...\n\n"
                    elif tool_name in ("add", "subtract", "multiply", "divide"):
                        yield "event: status\ndata: 🧮 Calculating...\n\n"

            # Stream final response
            if hasattr(message_chunk, "content") and message_chunk.content:
                if node == "model":
                    content = message_chunk.content
                    full_response += content

                    # Detect intent from emoji in content
                    if "🧮" in content:
                        yield "event: intent\ndata: math\n\n"
                    elif "📰" in content:
                        yield "event: intent\ndata: news\n\n"

                    safe_content = content.replace("\n", "\\n")
                    yield f"event: message\ndata: {safe_content}\n\n"

        # ── 4. Save assistant reply ────────────────────────────────────────────
        db.add(Message(conversation_id=conv_id, role="assistant", content=full_response))
        db.commit()

        yield "event: done\ndata: ✅ Done!\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )