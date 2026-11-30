# verityshield/models.py
"""Pydantic models for VerityShield."""

from enum import Enum
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime


class Classification(str, Enum):
    VERIFIED = "VERIFIED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    UNSUPPORTED = "UNSUPPORTED"
    CONFLICTING = "CONFLICTING"


class QuestionType(str, Enum):
    SINGLE_CHOICE = "single_choice"
    MULTI_CHOICE = "multi_choice"
    FREE_TEXT = "free_text"
    YES_NO = "yes_no"
    NUMERIC = "numeric"


# ===== Core Classes (expected by CLI, answerer, writer) =====

class Question(BaseModel):
    id: str
    row: int
    sheet: str
    question: str
    category: Optional[str] = None
    required: bool = True
    cell_ref: str


class Citation(BaseModel):
    chunk_id: str
    source: str
    excerpt: str
    location: Optional[str] = None


class Contradiction(BaseModel):
    type: Literal["value_mismatch", "date_stale", "policy_vs_impl", "semantic"]
    claim_a: str
    claim_b: str
    source_a: Citation
    source_b: Citation
    severity: Literal["high", "medium", "low"] = "high"


class Answer(BaseModel):
    model_config = ConfigDict(extra='allow')
    question_id: str
    question_text: str
    question_type: QuestionType = QuestionType.FREE_TEXT
    answer: str
    classification: Classification
    confidence: float = Field(ge=0.0, le=1.0)
    citations: List[Citation] = Field(default_factory=list)
    contradictions: List[Contradiction] = Field(default_factory=list)
    reasoning: str
    llm_model: str
    duration_ms: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ===== Ingestion / Parsing Classes =====

class QuestionnaireRow(BaseModel):
    row_idx: int
    sheet_name: str
    question_id: Optional[str] = None
    question_text: str
    question_type: QuestionType = QuestionType.FREE_TEXT
    options: List[str] = Field(default_factory=list)
    existing_answer: Optional[str] = None
    style: Dict[str, Any] = Field(default_factory=dict)
    merged_cells: List[str] = Field(default_factory=list)


class KnowledgeChunk(BaseModel):
    chunk_id: str
    source_path: str
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    embedding: Optional[List[float]] = None


class IngestionResult(BaseModel):
    total_files: int
    total_chunks: int
    files_processed: List[str]
    errors: List[str] = Field(default_factory=list)
    guardrail_actions: List[str] = Field(default_factory=list)


# ===== Evidence / Verification Classes =====

class Evidence(BaseModel):
    source: str
    chunk_id: str
    content: str
    relevance_score: float


class ContradictionDetail(BaseModel):
    question_id: str
    claim_1: str
    source_1: str
    claim_2: str
    source_2: str
    severity: str = "high"


# ===== Audit / Run Result =====

class AuditEntry(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    stage: str
    question_id: Optional[str] = None
    action: str
    input_data: Dict[str, Any] = Field(default_factory=dict)
    output_data: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RunResult(BaseModel):
    total_questions: int = 0
    verified: int = 0
    needs_review: int = 0
    unsupported: int = 0
    conflicting: int = 0
    contradictions_found: int = 0
    duration_seconds: float = 0.0
    output_path: str = ""
    audit_path: str = ""
    review_path: str = ""
    exit_code: int = 0
    errors: List[str] = Field(default_factory=list)
    guardrail_actions: List[str] = Field(default_factory=list)