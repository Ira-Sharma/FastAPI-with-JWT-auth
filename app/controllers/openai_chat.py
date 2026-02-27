import os
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.openai_chat import Conversation, Message
from app.schemas.openai_chat import ChatRequest, ChatResponse
import uuid
from openai import OpenAI
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage



router = APIRouter()


llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=os.getenv("OPENAI_API_KEY")
)

#######################################################################
# router = APIRouter()
# client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# class AskRequest(BaseModel):
#     question: str

# @router.post("/ask")
# def ask(data: AskRequest):
#     response = client.chat.completions.create(
#         model="gpt-4o-mini",
#         messages=[
#             {"role": "user", "content": data.question}
#         ]
#     )
    
#     return {"answer": response.choices[0].message.content}
###############################################################################




@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, db: Session = Depends(get_db)):

    conv_id = payload.conv_id

    # Check if conversation exists
    if conv_id:
        conversation = db.query(Conversation).filter(
            Conversation.id == conv_id
        ).first()
    else:
        conversation = None

    # If not exists → create new conversation
    if not conversation:
        conv_id = str(uuid.uuid4())
        conversation = Conversation(
            id=conv_id,
            type=conv_type
        )
        db.add(conversation)
        db.commit()
        # db.refresh(conversation)

    # Save user message
    user_msg = Message(
        conversation_id=conv_id,
        role="user",
        content=payload.question
    )
    db.add(user_msg)
    db.commit()

    conv_type = payload.type or "openai"



    history = db.query(Message).filter(
    Message.conversation_id == conv_id).order_by(Message.created_at.desc()).limit(10).all()
    history = list(reversed(history)) # Reverse so it becomes chronological again
    
    
    # formatted_history = [
    #     {"role": msg.role, "content": msg.content}
    #     for msg in history
    # ]
    
##### With Langchain
    formatted_messages = []

    for msg in history:
        if msg.role == "user":
            formatted_messages.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant":
            formatted_messages.append(AIMessage(content=msg.content))
            
            
  #######################################################################          
            
    # Call OpenAI
    # response = client.chat.completions.create(
    #     model="gpt-4o-mini",
    #     messages=formatted_history
    # )

    # answer = response.choices[0].message.content
    
  ####################################################################  
    
    # Call Langchain LLM
    response = llm.invoke(formatted_messages)
    answer = response.content

    # Save assistant message
    assistant_msg = Message(
        conversation_id=conv_id,
        role="assistant",
        content=answer
    )
    db.add(assistant_msg)
    db.commit()

    return {
        "conv_id": conv_id,
        "answer": answer
    }

