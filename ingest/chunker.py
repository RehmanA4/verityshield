"""Semantic chunker for knowledge base documents."""

import re
import hashlib
from pathlib import Path
from typing import List, Dict, Any
from dataclasses import dataclass

from ..models import KnowledgeChunk


@dataclass
class ChunkConfig:
    chunk_size: int = 512
    chunk_overlap: int = 50
    min_chunk_size: int = 20


def split_into_sentences(text: str) -> List[str]:
    sentences = re.split(r'(?<=[.!?])\s+', text)
    return [s.strip() for s in sentences if s.strip()]


def create_chunks(
    source_path: Path,
    content: str,
    config: ChunkConfig,
    metadata: Dict[str, Any] = None,
) -> List[KnowledgeChunk]:
    sentences = split_into_sentences(content)
    
    chunks = []
    current_chunk = []
    current_length = 0
    
    for sentence in sentences:
        sentence_len = len(sentence)
        
        if current_length + sentence_len > config.chunk_size and current_chunk:
            chunk_text = " ".join(current_chunk)
            chunks.append(_make_chunk(source_path, chunk_text, metadata))
            
            overlap_sentences = []
            overlap_length = 0
            for s in reversed(current_chunk):
                if overlap_length + len(s) <= config.chunk_overlap:
                    overlap_sentences.insert(0, s)
                    overlap_length += len(s)
                else:
                    break
            current_chunk = overlap_sentences
            current_length = overlap_length
        
        current_chunk.append(sentence)
        current_length += sentence_len
    
    if current_chunk:
        chunk_text = " ".join(current_chunk)
        if len(chunk_text) >= config.min_chunk_size:
            chunks.append(_make_chunk(source_path, chunk_text, metadata))
    
    return chunks


def _make_chunk(source_path: Path, content: str, metadata: Dict[str, Any] = None) -> KnowledgeChunk:
    chunk_id = hashlib.sha256(f"{source_path}:{content}".encode()).hexdigest()[:16]
    return KnowledgeChunk(
        chunk_id=chunk_id,
        source_path=str(source_path),
        content=content,
        metadata=metadata or {},
    )


def chunk_document(
    file_path: Path,
    text_chunks: List[str],
    config: ChunkConfig,
) -> List[KnowledgeChunk]:
    all_chunks = []
    metadata = {
        "file_name": file_path.name,
        "file_extension": file_path.suffix,
        "relative_path": str(file_path),
    }
    
    for text in text_chunks:
        chunks = create_chunks(file_path, text, config, metadata)
        all_chunks.extend(chunks)
    
    return all_chunks

def chunk_documents(
    file_texts: Dict[Path, List[str]],
    config: ChunkConfig,
) -> List[KnowledgeChunk]:
    """Process multiple documents."""
    all_chunks = []
    for file_path, text_chunks in file_texts.items():
        all_chunks.extend(chunk_document(file_path, text_chunks, config))
    return all_chunks