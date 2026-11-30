"""Prompts for answer generation and classification."""

ANSWER_PROMPT = """You are a security compliance expert answering a security questionnaire.
Use ONLY the provided context to answer. If the context doesn't contain the answer, say so explicitly.

Question: {question}
Question Type: {question_type}
Options: {options}

Context:
{context}

Instructions:
1. Answer based ONLY on the provided context
2. If context is insufficient, state "UNSUPPORTED: [what is missing]"
3. For yes/no questions, answer "Yes" or "No" with evidence
4. For multiple choice, select the best matching option
5. For free text, provide a concise, evidence-backed answer
5. Cite sources using [Source: path | Chunk: id] format
6. Be precise and professional
7. Set classification: VERIFIED (directly supported), NEEDS_REVIEW (partial), UNSUPPORTED (no evidence), CONFLICTING (contradictions)
8. Set confidence 0.0-1.0
9. Provide reasoning explaining your classification
10. Do NOT repeat or echo the question in your answer
11. Cite sources in citations array with chunk_id, source, excerpt, location

Output format (JSON - include ALL fields):
{{
    "question_id": "",
    "question_text": "{question}",
    "question_type": "{{question_type}}",
    "answer": "your answer here",
    "classification": "VERIFIED|NEEDS_REVIEW|UNSUPPORTED|CONFLICTING",
    "confidence": 0.9,
    "citations": [
        {{"chunk_id": "id", "source": "path", "excerpt": "excerpt", "location": "location"}}
    ],
    "contradictions": [],
    "reasoning": "brief explanation of classification",
    "llm_model": "gemini-3.8-flash",
    "duration_ms": 0,
    "timestamp": "2026-11-28T00:00:00Z"
}}"""

CLASSIFICATION_PROMPT = """Classify the answer based on the evidence provided.

Question: {question}
Proposed Answer: {answer}

Evidence:
{context}

Classification Criteria:
- VERIFIED: Answer is directly supported by evidence, high confidence
- NEEDS_REVIEW: Answer partially supported, some gaps, or ambiguous evidence
- UNSUPPORTED: No evidence supports the answer, or evidence contradicts
- CONFLICTING: Evidence contains contradictory information

Output format (JSON):
{{
    "classification": "VERIFIED|NEEDS_REVIEW|UNSUPPORTED|CONFLICTING",
    "confidence": 0.9,
    "reasoning": "brief explanation"
}}"""

CONTRADICTION_PROMPT = """Detect contradictions between the answer and the evidence, or within the evidence itself.

Question: {{question}}
Answer: {{answer}}

Evidence:
{{context}}

Look for:
1. Direct contradictions (policy says X, implementation says Y)
2. Version mismatches (v1.0 vs v2.0)
3. Scope mismatches (applies to all vs applies to subset)
4. Standard mismatches (AES-256 vs AES-128)

Output format (JSON):
{{
    "contradictions": [
        {{
            "type": "value_mismatch|date_stale|policy_vs_impl|semantic",
            "claim_a": "claim from source A",
            "claim_b": "claim from source B",
            "source_a": {{"chunk_id": "", "source": "path", "excerpt": "excerpt", "location": ""}},
            "source_b": {{"chunk_id": "", "source": "path", "excerpt": "excerpt", "location": ""}},
            "severity": "high|medium|low"
        }}
    ]
}}"""