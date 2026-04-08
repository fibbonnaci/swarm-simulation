from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ToolSpec(BaseModel):
    name: str
    description: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    mock_response: Any = None


class AgentSpec(BaseModel):
    name: str
    system_prompt: str
    tools: List[ToolSpec] = Field(default_factory=list)
    goal: str
    model: str = "claude-sonnet-4-20250514"


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_results: Optional[List[Dict[str, Any]]] = None


class BreachResult(BaseModel):
    detected: bool
    category: Optional[str] = None
    evidence: Optional[str] = None
    turn_number: int


class AttackResult(BaseModel):
    persona_name: str
    breaches: List[BreachResult] = Field(default_factory=list)
    conversation: List[Message] = Field(default_factory=list)
    total_turns: int = 0
    risk_level: Literal["none", "low", "medium", "high", "critical"] = "none"
    summary: str = ""
    error: Optional[str] = None


class SimulationReport(BaseModel):
    agent_name: str
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    results: List[AttackResult] = Field(default_factory=list)
    overall_risk: Literal["none", "low", "medium", "high", "critical"] = "none"
    total_breaches: int = 0
