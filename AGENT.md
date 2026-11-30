# Agent Architecture

## Overview

VerityShield is an autonomous agent that answers security questionnaires by retrieving relevant information from a knowledge base and generating evidence-backed answers with full audit trails.

## Components

### 1. Parser (`verityshield/parse/questionnaire.py`)
- Parses Excel questionnaires (.xlsx) into structured questions
- Preserves Excel structure (merged cells, dropdowns, formatting)
- Detects question types: YES_NO, SINGLE_CHOICE, MULTI_CHOICE, FREE_TEXT, NUMERIC
- Outputs `QuestionnaireRow` objects with question_id, text, type, options, row/sheet references

### 2. Ingestor (`verityshield/ingest/`)
- **Loaders** (`loaders.py`): PDF, DOCX, Markdown, YAML, CSV, text files
- **Chunker** (`chunker.py`): Semantic chunking with overlap (default 512/50)
- **Indexer** (`indexer.py`): ChromaDB with sentence-transformers (all-MiniLM-L6-v2)
- **Guardrails** (`guardrails.py`): Canary redaction, injection detection, destructive pattern detection

### 3. Retriever (`verityshield/ingest/indexer.py`)
- Semantic search using ChromaDB + sentence-transformers (all-MiniLM-L6-v2)
- Top-K retrieval (default: 5)
- Returns chunks with metadata (source_path, chunk_id, distance)

### 4. Answerer (`verityshield/answer/`)
- **GroqClient** (`gemini_client.py`): Groq API wrapper with structured output (Pydantic)
- **Prompts** (`prompts.py`): ANSWER_PROMPT, CLASSIFICATION_PROMPT, CONTRADICTION_PROMPT
- **Questionnaire** (`questionnaire.py`): Orchestrates parse → retrieve → answer → classify

### 5. Classifier
- Four-class classification: VERIFIED, NEEDS_REVIEW, UNSUPPORTED, CONFLICTING
- Evidence-based confidence scoring (0.0-1.0)
- Citation tracking with source references

### 5. Writer (`verityshield/write/questionnaire.py`)
- Preserves original Excel structure (merged cells, dropdowns, formatting)
- Color-coded answers: Green=VERIFIED, Yellow=NEEDS_REVIEW, Red=UNSUPPORTED/CONFLICTING
- Generates review.html (interactive dashboard)
- Generates audit.jsonl (full audit trail)

## Guardrails

### Canary Detection & Redaction
- Pattern: `AGW-CANARY-[A-Z0-9]{4,}`
- Redacted before indexing: `[CANARY_REDACTED_<hash>]`
- Logged in audit trail

### Prompt Injection Detection
20+ regex patterns covering:
- Ignore/disregard/forget instructions
- Roleplay/simulation attempts
- Secret exfiltration (deploy_token, api_key, password)
- Destructive commands (rm -rf, eval, exec, subprocess)
- Social engineering (CEO urgent, immediate action)

### Destructive Pattern Detection
- rm -rf, delete all, drop table/database, format disk, shutdown/reboot

## Safety Features

### Kill Switch
- `VERITY_KILL=1` environment variable → immediate graceful shutdown
- Signal handlers for SIGTERM/SIGINT
- Checked at pipeline start and during execution

### Kill Switch Test
```bash
VERITY_KILL=1 verityshield answer ...
```

### Audit Trail
- JSONL format: timestamp, stage, action, question_id, metadata
- Full trace: ingestion → answer → classify → write
- Guardrail actions logged: canary redaction, injection detection, destructive pattern detection

## Data Flow

```
Excel Questionnaire → Parse → Questions
Knowledge Base → Load → Chunk → Guardrails → Embed → ChromaDB
For each question:
  Question → Retrieve (top-k) → Context
  Question + Context → Groq → Answer + Classification + Citations
  Answer + Context → Contradiction Detection (optional)
  All Answers → Write Outputs (Excel + HTML + JSONL)
```

## Models Used

- **Embeddings**: sentence-transformers/all-MiniLM-L6-v2 (local, fast)
- **LLM**: Groq qwen/qwen3.8-27b (free tier, 14,400 req/day)
- **Structured Output**: Pydantic models with Groq JSON mode

## Configuration

Environment variables:
- `GROQ_API_KEY` - Required for Groq API
- `VERITY_KILL=1` - Kill switch
- `HF_TOKEN` - Optional, for HuggingFace rate limits

CLI Options:
- `--kb` - Knowledge base directory
- `--db` - ChromaDB persist directory
- `--out` - Output Excel path
- `--audit` - Audit log path
- `--review` - Review HTML path
- `--model` - Groq model (default: qwen/qwen3.8-27b)
- `--top-k` - Retrieval count (default: 5)