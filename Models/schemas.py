# Models/schemas.py
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class ExpertOutput(BaseModel):
    direction: Literal["up", "down", "flat"] = Field(
        ..., description="Predicted trend direction: 'up' (bullish), 'down' (bearish), or 'flat' (neutral)"
    )
    confidence: float = Field(
        ..., description="Confidence level of the prediction as a percentage between 0 and 100"
    )
    reasoning: str = Field(
        ..., description="Concise explanation of the prediction, referencing only the data fetched via tools"
    )

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, v: float) -> float:
        if v < 0:
            return 0.0
        if 0 < v <= 1.0:
            return v * 100.0
        if v > 100:
            return 100.0
        return float(v)


class SupervisorDecision(BaseModel):
    action: Literal["BUY", "SELL", "HOLD"] = Field(
        ..., description="Final trading action recommendation: BUY, SELL, or HOLD"
    )
    confidence: float = Field(
        ..., description="Confidence level of the decision as a percentage between 0 and 100"
    )
    reasoning: str = Field(
        ..., description="Brief explanation (max 2 sentences) justifying the action based on expert alignment/conflict"
    )
    direction: Literal["up", "down", "flat"] = Field(
        ..., description="Overall consensus price direction: up, down, or flat"
    )

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, v: float) -> float:
        if v < 0:
            return 0.0
        if 0 < v <= 1.0:
            return v * 100.0
        if v > 100:
            return 100.0
        return float(v)


class JudgeEvaluation(BaseModel):
    coherent: bool = Field(
        ..., description="Whether the supervisor's decision is logically consistent with the expert analyses"
    )
    logic_score: int = Field(
        ..., ge=1, le=5, description="Consistency and reasoning score from 1 (illogical) to 5 (highly logical)"
    )
    missing_data_hallucinated: bool = Field(
        ..., description="True if the supervisor references experts that had unavailable or error data"
    )
    contradictions: List[str] = Field(
        default_factory=list, description="List of detected logical contradictions or ignored experts"
    )
    explanation: str = Field(
        ..., description="Concise explanation (1-3 sentences) of the audit rating"
    )
    suggested_action: Optional[Literal["BUY", "SELL", "HOLD"]] = Field(
        default=None, description="Suggested action if the supervisor decision is incoherent"
    )
