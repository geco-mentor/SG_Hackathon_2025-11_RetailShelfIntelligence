"""
Chatbot API Router
Provides AI-powered chat interface for store managers to query analytics data
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from typing import List, Optional, Union, Any
from auth import get_current_user
from services.chatbot.openai_client import ChatbotService

router = APIRouter(prefix="/chatbot", tags=["chatbot"])


class ChatMessage(BaseModel):
    """Single chat message"""
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    """Request to send a message to chatbot"""
    message: str
    conversation_history: Optional[List[ChatMessage]] = []


class ChatResponse(BaseModel):
    """Response from chatbot"""
    response: str
    data: Optional[Any] = None  # Optional structured data (dict or list) for visualizations
    function_called: Optional[Union[str, List[str]]] = None  # Which analytics function(s) were called
    suggestions: List[str] = []  # Follow-up question suggestions


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    req: Request,
    current_user=Depends(get_current_user)
):
    """
    Chat with AI assistant about store analytics.

    The chatbot can answer questions about:
    - Store KPIs and compliance scores
    - Pending actions and priorities
    - Sales metrics and revenue
    - Product performance
    - Regional comparisons

    **Example queries:**
    - "What is my current compliance score?"
    - "Show me all high priority pending actions"
    - "What were my sales yesterday?"
    - "How does my store compare to regional average?"
    - "What are my top selling products this week?"
    """

    try:
        # Get access token from request header
        auth_header = req.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            print(f"[CHATBOT ERROR] Missing or invalid authorization header")
            raise HTTPException(status_code=401, detail="Missing or invalid authorization header")

        access_token = auth_header.replace("Bearer ", "")

        print(f"[CHATBOT] Request from user: {current_user.email} ({current_user.role})")
        print(f"[CHATBOT] Message: {request.message[:100]}...")

        # Initialize chatbot service
        chatbot = ChatbotService(current_user, access_token)

        # Convert Pydantic models to dicts for the service
        history = [{"role": msg.role, "content": msg.content} for msg in request.conversation_history]

        # Process the message
        response = await chatbot.process_message(
            message=request.message,
            conversation_history=history
        )

        return ChatResponse(**response)

    except ValueError as e:
        # OpenAI API key not configured
        print(f"[CHATBOT ERROR] Service not available: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail=f"Chatbot service not available: {str(e)}"
        )
    except HTTPException:
        # Re-raise HTTP exceptions (like 401)
        raise
    except Exception as e:
        print(f"[CHATBOT ERROR] Unexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred while processing your request: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """Check if chatbot service is healthy and OpenAI API key is configured"""
    import os

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        return {
            "status": "unhealthy",
            "error": "OPENAI_API_KEY not configured"
        }

    return {
        "status": "healthy",
        "model": os.getenv("CHATBOT_MODEL", "gpt-4-turbo-preview")
    }
