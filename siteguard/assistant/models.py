from typing import Optional

from pydantic import BaseModel, Field


class Citation(BaseModel):
    source: str  # e.g. "Decision record DEC-0003" or "fixtures/location_verification/VERIFICATION_FALSE.json"
    detail: str = ""


class AssistantReply(BaseModel):
    text: str
    citations: list[Citation] = Field(default_factory=list)
    intent: str
    grounded: bool = True
    guardrail: Optional[str] = None  # name of the guardrail that shaped the reply
    action_taken: Optional[str] = None  # safe, simulated tool the assistant ran
    ai_model: Optional[str] = None  # set when the text was phrased by the LLM from the grounded facts
    verified_figures: int = 0  # figures in the AI text that were checked against the sources
    source_facts: Optional[str] = None  # the grounded template answer the AI text was written from


class ChatTurn(BaseModel):
    role: str  # "user" or "assistant"
    text: str
    reply: Optional[AssistantReply] = None
