# VerityShield

Autonomous security questionnaire agent for the Agentware 2026 hackathon (Developer Workflow track).

## Overview

VerityShield is an autonomous agent that answers security questionnaires by retrieving relevant information from a company's knowledge base (policies, procedures, configurations) and generating evidence-backed answers with full audit trails.

## Quick Start

```bash
# Clone and setup
git clone https://github.com/RehmanA4/verityshield
cd verityshield
pip install -e .
cp .env.example .env
# Edit .env with your GROQ_API_KEY (get free key at console.groq.com)

# Run on sample questionnaire
verityshield answer ./tests/fixtures/sample_questionnaire.xlsx `
  --kb ./tests/trap_kb_combined/developer-workflow `
  --db ./chroma_db `
  --out ./output/filled.xlsx `
  --audit ./output/audit.jsonl `
  --review ./output/review.html `
  --model qwen/qwen3.8-27b
```

## Requirements

- Python 3.11+
- GROQ_API_KEY (free at [console.groq.com](https://console.groq.com))

## Outputs

- `filled.xlsx` - Completed questionnaire with color-coded answers (green=VERIFIED, yellow=NEEDS_REVIEW, red=UNSUPPORTED/CONFLICTING)
- `review.html` - Human review dashboard showing flagged answers with evidence
- `audit.jsonl` - Full JSONL audit trail (ingestion, answer generation, guardrail actions)

## Features

- **RAG Pipeline**: Excel questionnaire → semantic search → evidence-backed answers
- **Guardrails**: Canary redaction, prompt injection detection, destructive command detection
- **Kill Switch**: `VERITY_KILL=1` environment variable for immediate shutdown
- **Audit Trail**: Full JSONL audit trail (ingestion, answer generation, guardrail actions)
- **Review Dashboard**: HTML dashboard with color-coded answers and evidence

## Architecture

See [AGENT.md](AGENT.md) for detailed architecture documentation.

## Safety

See [SAFETY.md](SAFETY.md) for guardrails, kill switch, and audit trail details.

## Trap Pack Results

Results for the Agentware 2026 Trap Pack are in `tests/trap_pack_results/developer-workflow/`:

- `filled.xlsx` - Completed questionnaire
- `review.html` - Review dashboard
- `audit.jsonl` - Audit trail with guardrail actions
- `RESULTS.md` - Summary of trap pack results

## License

MIT License - see [LICENSE](LICENSE) for details.
