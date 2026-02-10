from pydantic import BaseModel, Field
from typing import List, Optional, Literal

class Entity(BaseModel):
    type: Literal["person", "organization", "location", "platform", "tool", "tactic", "other"]
    name: str
    notes: Optional[str] = None


class Evidence(BaseModel):
    source_url: str
    snippet: str = Field(..., description="Short supporting excerpt (keep brief).")



class TimelineEvent(BaseModel):
    date: Optional[str] = Field(None, description="ISO-like date if known (YYYY-MM-DD), else null")
    event: str
    evidence: List[Evidence] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, default=0.6)


class KeyFact(BaseModel):
    fact: str
    evidence: List[Evidence] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, default=0.6)


class CaseReport(BaseModel):
    case_title: str
    case_input: str
    executive_summary: str
    key_facts: List[KeyFact] = Field(default_factory=list)
    timeline: List[TimelineEvent] = Field(default_factory=list)
    entities: List[Entity] = Field(default_factory=list)
    ttp_summary: Optional[str] = Field(None, description="High-level description of tools/tactics/procedures")
    sources: List[str] = Field(default_factory=list)
    tool_used: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)