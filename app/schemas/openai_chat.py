from pydantic import BaseModel
from typing import Optional

# class QuestionRequest(BaseModel):
#     question: str

# class AnswerResponse(BaseModel):
#     answer: str


class ChatRequest(BaseModel):
    conv_id: Optional[str] = None
    question: str


class ChatResponse(BaseModel):
    conv_id: str
    answer: str