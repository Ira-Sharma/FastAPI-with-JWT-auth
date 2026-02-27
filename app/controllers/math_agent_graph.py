import json
import os
from typing import Annotated, Literal
from fastapi import APIRouter
from pydantic import BaseModel, Field

from langchain_openai import ChatOpenAI
from langchain.tools import tool
from langchain_core.messages import SystemMessage, HumanMessage, BaseMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict


# ── Pydantic models ──────────────────────────────────────────────────────────

class MathRequest(BaseModel):
    query: str


class MathOutput(BaseModel):
    result: float = Field(description="Final computed result")
    steps: list[str] = Field(description="Steps performed")
    confidence: float = Field(description="Confidence between 0 and 1")


class TwoNumberInput(BaseModel):
    a: float = Field(..., description="First number")
    b: float = Field(..., description="Second number")


# ── Tools ────────────────────────────────────────────────────────────────────

@tool(args_schema=TwoNumberInput)
def add(a: float, b: float) -> float:
    """Add two numbers and return the result."""
    return float(a + b)


@tool(args_schema=TwoNumberInput)
def subtract(a: float, b: float) -> float:
    """Subtract second number from first number."""
    return float(a - b)


@tool(args_schema=TwoNumberInput)
def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""
    return float(a * b)


@tool(args_schema=TwoNumberInput)
def divide(a: float, b: float) -> float:
    """Divide first number by second number."""
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return float(a / b)


tools = [add, subtract, multiply, divide]

SYSTEM_PROMPT = SystemMessage(content="""
You are a mathematical reasoning assistant.

Rules:
1. Always use tools for calculations.
2. Perform multi-step calculations step by step.
3. Keep track of intermediate results.
4. Return ONLY valid JSON in this format:

{
  "result": 0.0,
  "steps": ["step1", "step2"],
  "confidence": 0.0
}

Confidence Guidelines:
- 0.95 → Pure deterministic math
- 0.8–0.9 → Minor ambiguity resolved
- Below 0.8 → Unclear user input

Do not include any extra text outside JSON.
""")


# ── LangGraph State ──────────────────────────────────────────────────────────

class AgentState(TypedDict):
    # add_messages reducer appends new messages instead of overwriting
    messages: Annotated[list[BaseMessage], add_messages]


# ── LLM + tools ──────────────────────────────────────────────────────────────

llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0
)

llm_with_tools = llm.bind_tools(tools)


# ── Graph nodes ──────────────────────────────────────────────────────────────

def agent_node(state: AgentState) -> AgentState:
    """Call the LLM. Prepend system prompt on every call."""
    messages = [SYSTEM_PROMPT] + state["messages"]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}


def should_continue(state: AgentState) -> Literal["tools", "end"]:
    """Route to tool node if the LLM made tool calls, otherwise end."""
    last = state["messages"][-1]
    if hasattr(last, "tool_calls") and last.tool_calls:
        return "tools"
    return "end"


# ── Build the graph ───────────────────────────────────────────────────────────

tool_node = ToolNode(tools)  # handles tool dispatch + result messages

graph_builder = StateGraph(AgentState)

graph_builder.add_node("agent", agent_node)
graph_builder.add_node("tools", tool_node)

graph_builder.set_entry_point("agent")

graph_builder.add_conditional_edges(
    "agent",
    should_continue,
    {
        "tools": "tools",
        "end": END,
    }
)

# After tools run, always go back to the agent
graph_builder.add_edge("tools", "agent")

agent = graph_builder.compile()


# ── FastAPI router ────────────────────────────────────────────────────────────

router = APIRouter()


@router.post("/agent/math/graph", response_model=MathOutput)
async def solve_math(request: MathRequest):
    result = await agent.ainvoke(
        {
            "messages": [HumanMessage(content=request.query)]
        }
    )

    raw_content = result["messages"][-1].content
    parsed = json.loads(raw_content)
    return parsed

# # prints an ASCII diagram of the graph
# print(agent.get_graph().draw_ascii())

# # or save as PNG (requires pygraphviz or pillow)
# agent.get_graph().draw_mermaid_png(output_file_path="graph.png")

# # or just get the mermaid source
# print(agent.get_graph().draw_mermaid())