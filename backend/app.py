# backend/app.py
import uuid
from typing import List, Dict, Any, Union
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# Import our compiled agent graph
from backend.agent import agent_graph
from langchain_core.messages import HumanMessage, AIMessage

app = FastAPI(
    title="AI Customer Support Agent Backend",
    description="Backend API managing LangGraph execution, sessions, and live execution logs."
)

SESSIONS_DB: Dict[str, Dict[str, Any]] = {}

# ==========================================
# Helper: Extract clean string text from content
# ==========================================
def extract_text_content(content: Union[str, List[Any]]) -> str:
    """
    Safely converts LangChain's message content to a plain string.
    Handles both raw strings and structured blocks returned by newer LLM APIs.
    """
    if isinstance(content, str):
        return content
    elif isinstance(content, list):
        text_parts = []
        for part in content:
            if isinstance(part, str):
                text_parts.append(part)
            elif isinstance(part, dict):
                # Standard LangChain text part format
                if "text" in part:
                    text_parts.append(part["text"])
        return "".join(text_parts)
    return str(content)

# ==========================================
# 1. API Request/Response Schemas
# ==========================================
class ChatRequest(BaseModel):
    session_id: str
    message: str

class ChatResponse(BaseModel):
    session_id: str
    response: str
    messages: List[Dict[str, str]]
    logs: List[str]

class SessionInitResponse(BaseModel):
    session_id: str

# ==========================================
# 2. API Endpoints
# ==========================================

@app.post("/session", response_model=SessionInitResponse)
def create_session():
    """Generates a unique session ID and initializes its state in memory."""
    session_id = str(uuid.uuid4())
    SESSIONS_DB[session_id] = {
        "messages": [],
        "logs": []
    }
    return {"session_id": session_id}

@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """
    Accepts a user message, executes the LangGraph workflow, 
    stores the updated conversation history/logs, and returns the agent's response.
    """
    session_id = request.session_id
    
    if session_id not in SESSIONS_DB:
        raise HTTPException(
            status_code=404, 
            detail=f"Session {session_id} not found. Please initialize a session first."
        )
    
    current_session = SESSIONS_DB[session_id]
    
    # 1. Append the new user message to the historical chain
    user_msg = HumanMessage(content=request.message)
    current_session["messages"].append(user_msg)
    
    # 2. Invoke the state graph with the current session state
    inputs = {
        "messages": current_session["messages"],
        "logs": current_session["logs"]
    }
    
    try:
        outputs = agent_graph.invoke(inputs)
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"An error occurred in the agent runtime loop: {str(e)}"
        )
    
    # 3. Update memory state with the resulting outputs
    SESSIONS_DB[session_id]["messages"] = outputs["messages"]
    SESSIONS_DB[session_id]["logs"] = outputs["logs"]
    
    # Extract the final agent reply safely
    last_msg = outputs["messages"][-1]
    raw_agent_reply = last_msg.content if last_msg else "I apologize, I experienced a communication failure."
    agent_reply = extract_text_content(raw_agent_reply)
    
    # Convert internal LangChain BaseMessage objects to a clean serializable format for the frontend
    formatted_messages = []
    for msg in outputs["messages"]:
        clean_content = extract_text_content(msg.content)
        if not clean_content.strip():
            continue
            
        if isinstance(msg, HumanMessage):
            formatted_messages.append({"role": "user", "content": clean_content})
        elif isinstance(msg, AIMessage):
            # Only append actual chat text (ignore mid-loop tool calls for the customer's feed)
            formatted_messages.append({"role": "assistant", "content": clean_content})

    return {
        "session_id": session_id,
        "response": agent_reply,
        "messages": formatted_messages,
        "logs": outputs["logs"]
    }

@app.get("/session/{session_id}/logs", response_model=List[str])
def get_logs(session_id: str):
    """Retrieves all backend agent reasoning logs for the specific active session."""
    if session_id not in SESSIONS_DB:
        raise HTTPException(status_code=404, detail="Session not found.")
    return SESSIONS_DB[session_id]["logs"]

@app.get("/health")
def health_check():
    """Verifies that the backend API is up and running."""
    return {"status": "healthy"}