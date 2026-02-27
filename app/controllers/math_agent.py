import json
import os
from fastapi import APIRouter
from pydantic import BaseModel, Field

from langchain_openai import ChatOpenAI
from langchain.tools import tool
from langchain.agents import create_agent
from fastapi.responses import StreamingResponse


class MathRequest(BaseModel):
    query: str
    

class MathOutput(BaseModel):
    result: float = Field(description="Final computed result")
    steps: list[str] = Field(description="Steps performed")
    confidence: float = Field(description="Confidence between 0 and 1")
    
class TwoNumberInput(BaseModel):
    a: float = Field(..., description="First number")
    b: float = Field(..., description="Second number")
    

@tool(args_schema=TwoNumberInput)
def add(a: float, b: float) -> float:
    """Add two numbers and return the result."""
    result = float(a + b)
    # print(f"[TOOL] add called with a={a}, b={b} → result={result}")
    return result

@tool(args_schema=TwoNumberInput)
def subtract(a: float, b: float) -> float:
    """Subtract second number from first number."""
    result = float(a - b)
    # print(f"[TOOL] subtract called with a={a}, b={b} → result={result}")
    return result

@tool(args_schema=TwoNumberInput)
def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""
    result = float(a * b)
    # print(f"[TOOL] multiply called with a={a}, b={b} → result={result}")
    return result

@tool(args_schema=TwoNumberInput)
def divide(a: float, b: float) -> float:
    """Divide first number by second number."""
    if b == 0:
        raise ValueError("Cannot divide by zero")
    result = float(a / b)
    # print(f"[TOOL] divide called with a={a}, b={b} → result={result}")
    return result


llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=os.getenv("OPENAI_API_KEY"),
    temperature=0
)



agent = create_agent(
    model=llm,
    tools=[add, subtract, multiply, divide],
    system_prompt="""
You are a mathematical reasoning assistant.

Rules:
1. Always use tools for calculations.
2. Perform multi-step calculations step by step.
3. Keep track of intermediate results.
4. Return ONLY valid JSON in this format:

# {
#   "result": 0.0,
#   "steps": ["step1", "step2"],
#   "confidence": 0.0
# }

Confidence Guidelines:
- 0.95 → Pure deterministic math
- 0.8–0.9 → Minor ambiguity resolved
- Below 0.8 → Unclear user input

Do not include any extra text outside JSON.
"""         
)


router = APIRouter()

@router.post("/agent/math", response_model=MathOutput)
def solve_math(request: MathRequest):

    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": request.query
                }
            ]
        }
    )

    raw_content = result["messages"][-1].content

    parsed = json.loads(raw_content)

    return parsed
