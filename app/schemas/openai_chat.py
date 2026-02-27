from pydantic import BaseModel
from typing import Optional

# class QuestionRequest(BaseModel):
#     question: str

# class AnswerResponse(BaseModel):
#     answer: str


class ChatRequest(BaseModel):
    question: str
    conv_id: Optional[str] = None
    type: Optional[str] = "openai"


class ChatResponse(BaseModel):
    conv_id: str
    answer: str