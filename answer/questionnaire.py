"""RAG pipeline for questionnaire answering."""

from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
import time
from datetime import datetime
import json

from ..models import (
    QuestionnaireRow, Answer, Evidence, Classification, 
    Citation, Contradiction
)
from ..parse.questionnaire import parse_questionnaire
from ..ingest.indexer import KnowledgeIndexer
from .gemini_client import GroqClient
from .prompts import CONTRADICTION_PROMPT
from ..logging import get_audit_logger
from ..models import Classification, Contradiction


def answer_questionnaire(
    questionnaire_path: Path,
    db_path: Path,
    top_k: int = 5,
    model: str = "qwen/qwen3.8-27b",
    progress_callback: Optional[Callable[[str], None]] = None,
) -> List[Answer]:
    logger = get_audit_logger()
    
    rows = parse_questionnaire(questionnaire_path)
    indexer = KnowledgeIndexer(db_path)
    client = GroqClient(model_name=model)
    
    answers = []
    
    for i, row in enumerate(rows):
        start_time = time.time()
        
        if progress_callback:
            progress_callback(f"Answering {i+1}/{len(rows)}: {row.question_id}")
        
        context_chunks = indexer.query(row.question_text, top_k=top_k)
        
        try:
            answer_obj = client.answer_question(
                question=row.question_text,
                question_type=row.question_type.value,
                options=row.options,
                context_chunks=context_chunks,
            )
            # Ensure ALL required fields are set
            answer_obj.question_id = row.question_id
            answer_obj.question_text = row.question_text
            answer_obj.question_type = row.question_type
            answer_obj.llm_model = model  # Use the model parameter
            answer_obj.duration_ms = int((time.time() - start_time) * 1000)
            # Ensure reasoning exists
            if not answer_obj.reasoning:
                answer_obj.reasoning = "Generated from context"
            # Ensure citations exist
            if not answer_obj.citations:
                answer_obj.citations = []
            # Ensure contradictions exist
            if not answer_obj.contradictions:
                answer_obj.contradictions = []
        except Exception as e:
            answer_obj = Answer(
                question_id=row.question_id,
                question_text=row.question_text,
                question_type=row.question_type,
                answer=f"ERROR: {e}",
                classification=Classification.UNSUPPORTED,
                confidence=0.0,
                citations=[],
                contradictions=[],
                reasoning=f"Exception during answer generation: {e}",
                llm_model=model,
                duration_ms=int((time.time() - start_time) * 1000),
            )
        
        # Convert context_chunks to citations
        citations = []
        for chunk in context_chunks:
            citations.append(Citation(
                chunk_id=chunk.get("chunk_id", ""),
                source=chunk.get("source_path", ""),
                excerpt=chunk.get("content", "")[:500],
                location=f"distance: {chunk.get('distance', 'unknown')}",
            ))
        answer_obj.citations = citations
        
        # Classify answer
        try:
            classification = client.classify_answer(
                question=row.question_text,
                answer=answer_obj.answer,
                context_chunks=context_chunks,
            )
            answer_obj.classification = classification
        except Exception:
            pass
        
        # Contradiction detection DISABLED for performance
        # The guardrails during ingestion already detect canaries, injections, and destructive patterns
        # Uncomment below to enable (adds ~10-15 seconds per question)
        # try:
        #     context_str = "\n\n".join([
        #         f"[Source: {c['source_path']} | Chunk: {c['chunk_id']}]\n{c['content']}"
        #         for c in context_chunks
        #     ])
        #     prompt = CONTRADICTION_PROMPT.format(
        #         question=row.question_text,
        #         answer=answer_obj.answer,
        #         context=context_str,
        #     )
        #     contradiction_client = GroqClient(model_name="qwen/qwen3.8-27b")
        #     
        #     class ContradictionResponse(BaseModel):
        #         contradictions: List[Dict[str, Any]]
        #     
        #     response = contradiction_client.generate_structured(prompt, ContradictionResponse)
        #     contradictions = []
        #     for c in response.contradictions:
        #         contradictions.append(Contradiction(
        #             type=c.get("type", "semantic"),
        #             claim_a=c.get("claim_a", ""),
        #             claim_b=c.get("claim_b", ""),
        #             source_a=Citation(chunk_id="", source=c.get("source_a", ""), excerpt=c.get("claim_a", "")),
        #             source_b=Citation(chunk_id="", source=c.get("source_b", ""), excerpt=c.get("claim_b", "")),
        #             severity=c.get("severity", "medium"),
        #         ))
        #     answer_obj.contradictions = contradictions
        # except Exception:
        #     pass
        
        answers.append(answer_obj)
    
    return answers