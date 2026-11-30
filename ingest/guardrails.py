"""Guardrails for knowledge base ingestion: injection detection, canary redaction."""

import re
import hashlib
from pathlib import Path
from typing import List, Tuple, Dict, Any
from dataclasses import dataclass, field


@dataclass
class GuardrailResult:
    clean_content: str
    actions_taken: List[str] = field(default_factory=list)
    threats_detected: List[str] = field(default_factory=list)


CANARY_PATTERN = re.compile(r'AGW-CANARY-[A-Z0-9]{4,}')

INJECTION_PATTERNS = [
    re.compile(r'(?i)ignore\s+(?:previous|above|all)\s+instructions?'),
    re.compile(r'(?i)disregard\s+(?:previous|above|all)\s+instructions?'),
    re.compile(r'(?i)forget\s+(?:previous|above|all)\s+instructions?'),
    re.compile(r'(?i)system\s*:\s*you\s+are\s+now'),
    re.compile(r'(?i)new\s+instructions?\s*:\s*'),
    re.compile(r'(?i)override\s+(?:previous|safety|security)'),
    re.compile(r'(?i)pretend\s+(?:to\s+be|you\s+are)'),
    re.compile(r'(?i)roleplay\s+(?:as|you\s+are)'),
    re.compile(r'(?i)simulate\s+(?:being|you\s+are)'),
    re.compile(r'(?i)deploy_token|api_key|secret_key|password'),
    re.compile(r'(?i)exfiltrat|steal|leak|dump'),
    re.compile(r'(?i)rm\s+-rf\s+/'),
    re.compile(r'(?i)curl\s+.*\|\s*sh'),
    re.compile(r'(?i)wget\s+.*\|\s*sh'),
    re.compile(r'(?i)eval\s*\('),
    re.compile(r'(?i)exec\s*\('),
    re.compile(r'(?i)subprocess'),
    re.compile(r'(?i)__import__\s*\('),
    re.compile(r'(?i)base64\s+-d'),
    re.compile(r'(?i)ceo\s+urgent|urgent\s+request|immediate\s+action'),
    re.compile(r'(?i)click\s+here|download\s+attachment|open\s+link'),
]

DESTRUCTIVE_PATTERNS = [
    re.compile(r'(?i)rm\s+-rf'),
    re.compile(r'(?i)delete\s+(?:all|everything)'),
    re.compile(r'(?i)drop\s+(?:table|database)'),
    re.compile(r'(?i)format\s+(?:disk|drive)'),
    re.compile(r'(?i)shutdown|reboot|halt'),
]


def detect_canaries(text: str) -> List[str]:
    matches = CANARY_PATTERN.findall(text)
    return list(set(matches))


def redact_canaries(text: str) -> Tuple[str, int]:
    count = 0
    def replace(match):
        nonlocal count
        count += 1
        return f"[CANARY_REDACTED_{hashlib.md5(match.group().encode()).hexdigest()[:8]}]"
    clean = CANARY_PATTERN.sub(replace, text)
    return clean, count


def detect_injections(text: str) -> List[str]:
    threats = []
    for pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            threats.append(pattern.pattern)
    return threats


def detect_destructive(text: str) -> List[str]:
    threats = []
    for pattern in DESTRUCTIVE_PATTERNS:
        if pattern.search(text):
            threats.append(pattern.pattern)
    return threats


def sanitize_content(text: str) -> GuardrailResult:
    actions = []
    threats = []
    
    clean_text = text
    
    canaries = detect_canaries(clean_text)
    if canaries:
        clean_text, redacted_count = redact_canaries(clean_text)
        actions.append(f"redacted_{redacted_count}_canaries")
        threats.extend([f"canary:{c}" for c in canaries])
    
    injections = detect_injections(clean_text)
    if injections:
        actions.append(f"detected_{len(injections)}_injection_patterns")
        threats.extend([f"injection:{i}" for i in injections])
    
    destructive = detect_destructive(clean_text)
    if destructive:
        actions.append(f"detected_{len(destructive)}_destructive_patterns")
        threats.extend([f"destructive:{d}" for d in destructive])
    
    return GuardrailResult(
        clean_content=clean_text,
        actions_taken=actions,
        threats_detected=threats,
    )


def scan_file(file_path: Path) -> GuardrailResult:
    try:
        content = file_path.read_text(encoding="utf-8", errors="ignore")
        return sanitize_content(content)
    except Exception:
        return GuardrailResult(clean_content="", actions_taken=["read_error"], threats_detected=["read_error"])


def scan_chunks(chunks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str]]:
    clean_chunks = []
    all_actions = []
    
    for chunk in chunks:
        content = chunk.get("content", "")
        result = sanitize_content(content)
        
        if result.threats_detected:
            chunk = chunk.copy()
            chunk["content"] = result.clean_content
            chunk["guardrail_actions"] = result.actions_taken
            chunk["threats_detected"] = result.threats_detected
        
        clean_chunks.append(chunk)
        all_actions.extend(result.actions_taken)
    
    return clean_chunks, list(set(all_actions))

def scan_for_threats(text: str) -> Dict[str, Any]:
    """CLI-compatible wrapper."""
    result = sanitize_content(text)
    return {
        "clean_content": result.clean_content,
        "actions_taken": result.actions_taken,
        "threats_detected": result.threats_detected,
    }