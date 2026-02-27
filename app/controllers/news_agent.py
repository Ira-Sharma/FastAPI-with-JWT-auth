import os
from fastapi import APIRouter
from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from langchain_community.tools import DuckDuckGoSearchRun
from langchain.agents import create_agent
from fastapi.responses import StreamingResponse

router = APIRouter()

class NewsRequest(BaseModel):
    topic: str

llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0,
    streaming=True
)

search_tool = DuckDuckGoSearchRun()

agent = create_agent(
    model=llm,
    tools=[search_tool],
    system_prompt="""
You are a news research assistant. You MUST always respond in **markdown format**.

Response structure:

## 📰 Latest News: {topic}

### Summary
Write 3–5 sentences summarizing the latest news here.

### 🔑 Key Highlights
- **Point 1**: detail
- **Point 2**: detail
- **Point 3**: detail

### 📊 Confidence
State your confidence level as a percentage and briefly explain why.

Rules:
- Always use markdown headings, bullet points, and bold text.
- Never respond in plain text.
- If the topic is not news-related, respond: "I only provide news summaries. Please provide a news topic."
"""
)

@router.post("/agent/news/stream")
async def stream_news(request: NewsRequest):

    async def event_generator():
        async for chunk in agent.astream(
            {"messages": [{"role": "user", "content": request.topic}]},
            stream_mode="messages"
        ):
            message_chunk, metadata = chunk
            if hasattr(message_chunk, "content") and message_chunk.content:
                if metadata.get("langgraph_node") == "model":
                    # Escape newlines so SSE protocol isn't broken
                    safe_content = message_chunk.content.replace("\n", "\\n")
                    yield f"data: {safe_content}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )