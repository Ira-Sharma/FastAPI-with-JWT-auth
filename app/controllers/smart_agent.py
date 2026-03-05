import os
import uuid
import json
from typing import List

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from langchain_openai import ChatOpenAI
from langchain_community.tools import DuckDuckGoSearchRun
from langchain.agents import create_agent

from app.controllers.math_agent import add, subtract, multiply, divide
from app.utils.auth import get_current_user
from app.database import get_db, SessionLocal   # ← SessionLocal for the generator's own session
from app.models.openai_chat import Conversation, Message


router = APIRouter()

# ──────────────────────────────────────────────────────────────────────────────
# Schemas
# ──────────────────────────────────────────────────────────────────────────────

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


# ──────────────────────────────────────────────────────────────────────────────
# LLM + Agent
# ──────────────────────────────────────────────────────────────────────────────

agent_system_prompt = """
You are a smart assistant with two capabilities:

1. **Math**: Use the add, subtract, multiply, divide tools for any calculations.
2. **News**: Use the web search tool to find latest news on any topic.

Decide which tools to use based on the user's message.

For MATH responses, use this format:
## 🧮 Math Result
### Steps
- Step 1: description=> $expression$
- Step 2: description=> $expression$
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

llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0,
    streaming=True,
)

search_tool = DuckDuckGoSearchRun()

agent = create_agent(
    model=llm,
    tools=[search_tool, add, subtract, multiply, divide],
    system_prompt=agent_system_prompt,
)


# ──────────────────────────────────────────────────────────────────────────────
# Metadata extractor using OpenAI Responses API directly
# ──────────────────────────────────────────────────────────────────────────────

async def extract_metadata(user_message: str, assistant_reply: str) -> dict:
    schema = {
        "type": "object",
        "properties": {
            "tool_call": {
                "type": "boolean",
                "description": "Whether a tool was used to answer the question"
            },
            "tool": {
                "type": ["string", "null"],
                "description": "Name of the tool used: duckduckgo_search, add, subtract, multiply, or divide. Null if no tool was used.",
            },
            "title": {
                "type": "string",
                "description": "A 4 short words summary title of the conversation"
            },
        },
        "required": ["tool_call", "tool", "title"],
        "additionalProperties": False,
    }

    payload = {
        "model": "gpt-4o-mini",
        "input": [
            {
                "role": "user",
                "content": (
                    f"Given this conversation:\n"
                    f"User: {user_message}\n"
                    f"Assistant: {assistant_reply[:600]}\n\n"
                    f"Extract the metadata fields."
                ),
            }
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "conversation_meta",
                "schema": schema,
                "strict": True,
            }
        },
    }

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            "https://api.openai.com/v1/responses",
            headers={
                "Authorization": f"Bearer {os.getenv('OPENAI_API_KEY')}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        resp.raise_for_status()
        data = resp.json()

    raw = data["output"][0]["content"][0]["text"]
    return json.loads(raw)


# ──────────────────────────────────────────────────────────────────────────────
# GET /agent/conversations
# ──────────────────────────────────────────────────────────────────────────────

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
            .all()
        )
        result.append(
            ConversationSummary(
                id=conv.id,
                type=conv.type,
                title=conv.title or "New conversation",
                created_at=str(conv.created_at),
                message_count=len(msgs),
            )
        )
    return result


# ──────────────────────────────────────────────────────────────────────────────
# GET /agent/conversations/{conv_id}
# ──────────────────────────────────────────────────────────────────────────────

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
        title=conv.title or "New conversation",
        created_at=str(conv.created_at),
        messages=[
            MessageOut(
                id=str(m.id),
                role=m.role,
                content=m.content,
                created_at=str(m.created_at),
            )
            for m in msgs
        ],
    )


# ──────────────────────────────────────────────────────────────────────────────
# DELETE /agent/conversations/{conv_id}
# ──────────────────────────────────────────────────────────────────────────────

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


# ──────────────────────────────────────────────────────────────────────────────
# POST /agent/chat/stream
# ──────────────────────────────────────────────────────────────────────────────

@router.post("/agent/chat/stream")
async def stream_chat(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    # ── 1. Get or create conversation ─────────────────────────────────────────
    # We do this with the request-scoped `db` BEFORE the generator starts,
    # while the session is still alive and attached.
    conv_id = request.conv_id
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
        conv_id = str(uuid.uuid4())
        conversation = Conversation(
            id=conv_id,
            user_id=current_user.id,
            type="news_math",
            title="New conversation",
        )
        db.add(conversation)
        db.commit()

    # ── 2. Save user message ───────────────────────────────────────────────────
    db.add(Message(conversation_id=conv_id, role="user", content=request.message))
    db.commit()

    # ── 3. Load full history and extract plain dicts NOW ──────────────────────
    # We extract to plain dicts immediately so we don't rely on the ORM session
    # inside the generator (the session closes when stream_chat returns).
    history = (
        db.query(Message)
        .filter(Message.conversation_id == conv_id)
        .order_by(Message.created_at.asc())
        .all()
    )
    # ── Convert to plain dicts here, while session is still open ──────────────
    formatted_history = [{"role": m.role, "content": m.content} for m in history]
    # Capture conv_id and fallback title as plain values (no ORM dependency)
    fallback_title: str = conversation.title or "New conversation"

    # ── 4. Streaming generator ─────────────────────────────────────────────────
    async def event_generator():
        # Fresh session owned entirely by this generator.
        # The request-scoped `db` will be closed by FastAPI after stream_chat
        # returns — this gen_db stays open for the full stream duration.
        gen_db: Session = SessionLocal()
        try:
            yield f"event: conversation\ndata: {conv_id}\n\n"
            yield "event: status\ndata: 🔍 Thinking...\n\n"

            full_response = ""
            tool_called   = False
            tool_used     = None

            print("[agent] starting astream...")
            async for chunk in agent.astream(
                {"messages": formatted_history},
                stream_mode="messages",
            ):
                message_chunk, meta = chunk
                node = meta.get("langgraph_node")

                # ── Detect + announce tool usage ───────────────────────────────
                if node == "tools" and hasattr(message_chunk, "name") and message_chunk.name:
                    tool_called = True
                    tool_used   = message_chunk.name
                    if tool_used == "duckduckgo_search":
                        yield "event: status\ndata: 🌐 Searching the web...\n\n"
                    elif tool_used in ("add", "subtract", "multiply", "divide"):
                        yield "event: status\ndata: 🧮 Calculating...\n\n"

                # ── Stream model text tokens live ──────────────────────────────
                if node == "model" and hasattr(message_chunk, "content") and message_chunk.content:
                    content        = message_chunk.content
                    full_response += content
                    safe           = content.replace("\n", "\\n")
                    yield f"event: message\ndata: {safe}\n\n"

            if not full_response:
                yield "event: error\ndata: No response from agent\n\n"
                return

            # ── Extract structured metadata via OpenAI Responses API ───────────
            title = fallback_title
            try:
                meta_result = await extract_metadata(request.message, full_response)
                tool_called = meta_result["tool_call"]
                tool_used   = meta_result["tool"]
                title       = meta_result["title"]
            except Exception as e:
                print(f"[extract_metadata error] {e}")
                title = request.message[:60] + ("…" if len(request.message) > 60 else "")

            # ── Send metadata to frontend ──────────────────────────────────────
            yield f"event: metadata\ndata: {json.dumps({'tool_call': tool_called, 'tool': tool_used, 'title': title})}\n\n"

            # ── Persist assistant message + update title using gen_db ──────────
            # gen_db is alive here — no detached-session issues.
            gen_db.add(Message(conversation_id=conv_id, role="assistant", content=full_response))
            conv_record = gen_db.query(Conversation).filter(Conversation.id == conv_id).first()
            if conv_record:
                conv_record.title = title
            gen_db.commit()

            yield "event: done\ndata: ✅ Done!\n\n"

        except Exception as e:
            import traceback
            print(f"[event_generator CRASH]\n{traceback.format_exc()}")
            yield f"event: error\ndata: {str(e)}\n\n"
        finally:
            gen_db.close()   # always release the session

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )