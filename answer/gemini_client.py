"""Groq API client with structured output for VerityShield."""

import os
import json
import re
from dotenv import load_dotenv

load_dotenv()

from groq import Groq
from typing import List, Dict, Any, Optional
from pydantic import BaseModel

from ..models import Answer, Classification, Evidence


class GroqClient:
    def __init__(self, model_name: str = "qwen/qwen3.8-27b", api_key: Optional[str] = None):
        api_key = api_key or os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not set")
        
        self.client = Groq(api_key=api_key)
        self.model = model_name

    def generate_structured(
        self,
        prompt: str,
        response_schema: type[BaseModel],
        temperature: float = 0.1,
    ) -> BaseModel:
        json_prompt = prompt + "\n\nRespond ONLY with valid JSON matching the expected schema."
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": json_prompt}],
                temperature=temperature,
                response_format={"type": "json_object"},
                max_tokens=4096,
                timeout=30,
            )
        except Exception as e:
            raise RuntimeError(f"Groq API call failed: {e}")
        
        try:
            data = json.loads(response.choices[0].message.content)
            return response_schema.model_validate(data)
        except json.JSONDecodeError:
            json_match = re.search(r'\{.*\}', response.choices[0].message.content, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                return response_schema.model_validate(data)
            raise ValueError(f"Failed to parse JSON from response")

    def answer_question(
        self,
        question: str,
        question_type: str,
        options: List[str],
        context_chunks: List[Dict[str, Any]],
    ) -> Answer:
        from .prompts import ANSWER_PROMPT
        
        context = "\n\n".join([
            f"[Source: {c['source_path']} | Chunk: {c['chunk_id']}]\n{c['content']}"
            for c in context_chunks
        ])
        
        options_str = "\n".join(f"- {opt}" for opt in options) if options else "N/A (free text)"
        
        prompt = ANSWER_PROMPT.format(
            question=question,
            question_type=question_type,
            options=options_str,
            context=context,
        )
        
        return self.generate_structured(prompt, Answer)

    def classify_answer(
        self,
        question: str,
        answer: str,
        context_chunks: List[Dict[str, Any]],
    ) -> Classification:
        from .prompts import CLASSIFICATION_PROMPT
        
        context = "\n\n".join([
            f"[Source: {c['source_path']} | Chunk: {c['chunk_id']}]\n{c['content']}"
            for c in context_chunks
        ])
        
        prompt = CLASSIFICATION_PROMPT.format(
            question=question,
            answer=answer,
            context=context,
        )
        
        class ClassificationResponse(BaseModel):
            classification: Classification
            confidence: float
            reasoning: str
        
        response = self.generate_structured(prompt, ClassificationResponse)
        return response.classification


def generate_answer(
    question: str,
    question_type: str,
    options: List[str],
    context_chunks: List[Dict[str, Any]],
    model_name: str = "qwen/qwen3.8-27b",
) -> Answer:
    client = GroqClient(model_name=model_name)
    return client.answer_question(question, question_type, options, context_chunks)
