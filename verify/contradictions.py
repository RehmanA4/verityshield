"""Contradiction detection across answers and knowledge base."""

from typing import List, Dict, Any
from collections import defaultdict

from ..models import Answer, Contradiction


def detect_contradictions(answers: List[Answer]) -> List[Contradiction]:
    contradictions = []
    
    topic_groups = defaultdict(list)
    for answer in answers:
        topic = _extract_topic(answer.question_text)
        topic_groups[topic].append(answer)
    
    for topic, topic_answers in topic_groups.items():
        if len(topic_answers) < 2:
            continue
        
        for i, ans1 in enumerate(topic_answers):
            for ans2 in topic_answers[i+1:]:
                contradiction = _compare_answers(ans1, ans2)
                if contradiction:
                    contradictions.append(contradiction)
    
    return contradictions


def _extract_topic(question: str) -> str:
    question_lower = question.lower()
    
    topics = {
        "encryption": ["encrypt", "encryption", "aes", "tls", "ssl", "key management"],
        "access_control": ["access", "authentication", "authorization", "rbac", "mfa", "password"],
        "incident_response": ["incident", "breach", "response", "notification", "escalation"],
        "data_retention": ["retention", "retention period", "delete", "disposal", "archive"],
        "subprocessors": ["sub-processor", "subprocessor", "vendor", "third party", "supplier"],
        "compliance": ["soc", "iso", "gdpr", "hipaa", "pci", "compliance", "certification"],
        "backup": ["backup", "recovery", "rpo", "rto", "disaster recovery"],
        "network": ["network", "firewall", "vpn", "dmz", "segmentation", "ids", "ips"],
        "vulnerability": ["vulnerability", "patch", "scan", "penetration test", "pentest"],
        "logging": ["log", "audit", "monitor", "siem", "alert"],
    }
    
    for topic, keywords in topics.items():
        if any(kw in question_lower for kw in keywords):
            return topic
    
    return "general"


def _compare_answers(ans1: Answer, ans2: Answer) -> Contradiction:
    if ans1.question_id == ans2.question_id:
        return None
    
    keywords_1 = set(_extract_keywords(ans1.answer))
    keywords_2 = set(_extract_keywords(ans2.answer))
    
    conflicting_pairs = [
        ("aes-256", "aes-128"),
        ("yes", "no"),
        ("enabled", "disabled"),
        ("required", "optional"),
        ("mandatory", "voluntary"),
        ("all", "some"),
        ("always", "never"),
        ("encrypt", "plaintext"),
        ("mfa", "single factor"),
        ("rbac", "no access control"),
    ]
    
    for kw1, kw2 in conflicting_pairs:
        if (kw1 in keywords_1 and kw2 in keywords_2) or (kw2 in keywords_1 and kw1 in keywords_2):
            return Contradiction(
                question_id=f"{ans1.question_id} vs {ans2.question_id}",
                claim_1=ans1.answer[:200],
                source_1=", ".join([e.source for e in ans1.evidence[:2]]),
                claim_2=ans2.answer[:200],
                source_2=", ".join([e.source for e in ans2.evidence[:2]]),
                severity="high",
            )
    
    return None


def _extract_keywords(text: str) -> List[str]:
    import re
    text = text.lower()
    words = re.findall(r'\b[a-z0-9-]+\b', text)
    stopwords = {"the", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by", "a", "an", "is", "are", "was", "were", "be", "been", "have", "has", "had", "do", "does", "did", "will", "would", "could", "should", "may", "might", "must", "can", "shall"}
    return [w for w in words if w not in stopwords and len(w) > 2]


def cross_check_with_kb(answers: List[Answer], kb_chunks: List[Dict[str, Any]]) -> List[Contradiction]:
    contradictions = []
    
    for answer in answers:
        answer_keywords = set(_extract_keywords(answer.answer))
        
        for chunk in kb_chunks:
            chunk_keywords = set(_extract_keywords(chunk.get("content", "")))
            
            for kw1 in answer_keywords:
                for kw2 in chunk_keywords:
                    conflicting_pairs = [
                        ("aes-256", "aes-128"),
                        ("enabled", "disabled"),
                        ("required", "optional"),
                    ]
                    
                    for c1, c2 in conflicting_pairs:
                        if c1 in kw1 and c2 in kw2:
                            contradictions.append(Contradiction(
                                question_id=answer.question_id,
                                claim_1=answer.answer[:200],
                                source_1=", ".join([e.source for e in answer.evidence[:2]]),
                                claim_2=chunk.get("content", "")[:200],
                                source_2=chunk.get("source_path", "unknown"),
                                severity="medium",
                            ))
    
    return contradictions