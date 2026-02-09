"""Configuration management for Linear webhook automation."""
import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration."""
    
    # Linear API
    LINEAR_API_KEY: str = os.getenv("LINEAR_API_KEY", "")
    LINEAR_API_URL: str = "https://api.linear.app/graphql"
    
    # Cursor Agent
    CURSOR_AGENT_USER_ID: str = os.getenv("CURSOR_AGENT_USER_ID", "")
    
    # Status Configuration
    DONE_STATUS_NAME: str = os.getenv("DONE_STATUS_NAME", "Done")
    TODO_STATUS_NAME: str = os.getenv("TODO_STATUS_NAME", "Todo")
    
    # Webhook Security
    WEBHOOK_SECRET: Optional[str] = os.getenv("WEBHOOK_SECRET")
    
    # Optional Filters
    FILTER_LABELS: Optional[str] = os.getenv("FILTER_LABELS")
    
    # Server Configuration
    PORT: int = int(os.getenv("PORT", "8000"))
    HOST: str = os.getenv("HOST", "0.0.0.0")
    
    @classmethod
    def validate(cls) -> list[str]:
        """Validate required configuration."""
        errors = []
        
        if not cls.LINEAR_API_KEY:
            errors.append("LINEAR_API_KEY is required")
        
        if not cls.CURSOR_AGENT_USER_ID:
            errors.append("CURSOR_AGENT_USER_ID is required")
        
        return errors
