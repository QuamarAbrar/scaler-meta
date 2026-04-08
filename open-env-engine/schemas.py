"""
schemas.py - Pydantic request/response models for the OpenWebEnv API.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ResetRequest(BaseModel):
    """Payload for POST /reset"""
    brand_name: str = Field(..., description="The brand or company name for the project.")
    purpose: str = Field(..., description="The primary goal or purpose of the landing page.")


class PromptRequest(BaseModel):
    """Payload for POST /prompt (Iterative prompt feature)"""
    prompt: str = Field(..., description="The natural language prompt from the user.")
    model: str = Field("groq/llama-3.3-70b-versatile", description="The LLM model string.")
    api_key: Optional[str] = Field(None, description="The API key for the model.")


class StepRequest(BaseModel):
    """
    Payload for POST /v1/step.
    
    The payload must map to the Phase specs:
      Phase 1 → brand_name, purpose, aesthetic_preset
      Phase 2-4 → code_string or component_logic
    """
    # Phase 1
    brand_name: Optional[str] = Field(None, description="The brand name (Phase 1)")
    purpose: Optional[str] = Field(None, description="The primary goal (Phase 1)")
    aesthetic_preset: Optional[str] = Field(None, description="The visual foundation (Phase 1)")
    
    # Phase 2-4
    code_string: Optional[str] = Field(None, description="Raw generated code (Phase 2-4)")
    component_logic: Optional[str] = Field(None, description="React component structural logic (Phase 2-4)")
    
    # Optional LLM override
    model: str = Field("groq/llama-3.3-70b-versatile", description="The LLM model to use if generating.")
    api_key: Optional[str] = Field(None, description="API key for the model.")
    
    # We maintain action_payload for backward compatibility with the legacy engine functions
    action_payload: Optional[Dict[str, Any]] = Field(None, description="Raw fallback payload.")


class GenerateRequest(BaseModel):
    """Payload for POST /v1/generate — autonomous full-site generation."""
    brand_name: str = Field(..., description="The brand or company name.")
    purpose: str = Field(..., description="The primary goal or purpose of the landing page.")
    model: str = Field("groq/llama-3.3-70b-versatile", description="The LLM model string.")
    api_key: Optional[str] = Field(None, description="The API key for the model.")


class EnvStateResponse(BaseModel):
    """Unified response wrapping state + agent instruction."""
    state: Dict[str, Any]
    message: str
    success: bool = True
    error: Optional[str] = None
