"""ChromaDB indexer for knowledge base."""

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
import hashlib
import json

from .loaders import iter_knowledge_base
from .chunker import chunk_document, ChunkConfig
from .guardrails import scan_chunks
from ..models import IngestionResult, KnowledgeChunk
from ..logging import get_audit_logger


EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION_NAME = "verityshield_kb"


class KnowledgeIndexer:
    def __init__(self, db_path: Path, embedding_model: str = EMBEDDING_MODEL):
        self.db_path = Path(db_path)
        self.db_path.mkdir(parents=True, exist_ok=True)
        
        self.client = chromadb.PersistentClient(
            path=str(self.db_path),
            settings=Settings(anonymized_telemetry=False),
        )
        
        self.embedding_model = SentenceTransformer(embedding_model)
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def index_chunks(self, chunks: List[KnowledgeChunk]) -> int:
        if not chunks:
            return 0
        
        ids = [c.chunk_id for c in chunks]
        documents = [c.content for c in chunks]
        metadatas = [
            {**c.metadata, "source_path": c.source_path, "chunk_id": c.chunk_id}
            for c in chunks
        ]
        
        embeddings = self.embedding_model.encode(documents, show_progress_bar=False).tolist()
        
        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        
        return len(chunks)

    def query(self, query_text: str, top_k: int = 5) -> List[Dict[str, Any]]:
        query_embedding = self.embedding_model.encode([query_text]).tolist()[0]
        
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )
        
        chunks = []
        if results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                chunks.append({
                    "content": doc,
                    "metadata": results["metadatas"][0][i],
                    "distance": results["distances"][0][i],
                    "chunk_id": results["metadatas"][0][i].get("chunk_id", ""),
                    "source_path": results["metadatas"][0][i].get("source_path", ""),
                })
        
        return chunks

    def get_stats(self) -> Dict[str, Any]:
        count = self.collection.count()
        return {"total_chunks": count, "collection": COLLECTION_NAME}

    def clear(self) -> None:
        self.client.delete_collection(COLLECTION_NAME)
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )


def ingest_knowledge_base(
    kb_path: Path,
    db_path: Path,
    chunk_size: int = 512,
    chunk_overlap: int = 50,
    force_reindex: bool = False,
    progress_callback: Optional[Callable[[str], None]] = None,
) -> IngestionResult:
    logger = get_audit_logger()
    indexer = KnowledgeIndexer(db_path)
    
    if force_reindex:
        if progress_callback:
            progress_callback("Clearing existing index...")
        indexer.clear()
        if logger:
            logger.log_stage("ingest", "clear_index", metadata={"db_path": str(db_path)})
    
    config = ChunkConfig(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    
    files_processed = []
    all_chunks = []
    errors = []
    guardrail_actions = []
    
    for file_path, text_chunks in iter_knowledge_base(kb_path):
        try:
            if progress_callback:
                progress_callback(f"Processing {file_path.name}...")
            
            chunks = chunk_document(file_path, text_chunks, config)
            
            chunk_dicts = [
                {"content": c.content, "metadata": c.metadata, "chunk_id": c.chunk_id, "source_path": c.source_path}
                for c in chunks
            ]
            
            clean_chunks, actions = scan_chunks(chunk_dicts)
            guardrail_actions.extend(actions)
            
            clean_knowledge_chunks = [
                KnowledgeChunk(
                    chunk_id=c["chunk_id"],
                    source_path=c["source_path"],
                    content=c["content"],
                    metadata=c["metadata"],
                )
                for c in clean_chunks
            ]
            
            all_chunks.extend(clean_knowledge_chunks)
            files_processed.append(str(file_path))
            
            if logger:
                logger.log_stage(
                    "ingest",
                    "file_processed",
                    metadata={"file": str(file_path), "chunks": len(clean_knowledge_chunks)},
                )
                
        except Exception as e:
            error_msg = f"{file_path}: {e}"
            errors.append(error_msg)
            if logger:
                logger.log_stage("ingest", "file_error", metadata={"file": str(file_path), "error": str(e)})
    
    if progress_callback:
        progress_callback(f"Indexing {len(all_chunks)} chunks...")
    
    indexed_count = indexer.index_chunks(all_chunks)
    
    if logger:
        logger.log_stage(
            "ingest",
            "complete",
            metadata={"files": len(files_processed), "chunks": indexed_count, "errors": len(errors), "guardrail_actions": guardrail_actions},
        )
    
    return IngestionResult(
        total_files=len(files_processed),
        total_chunks=indexed_count,
        files_processed=files_processed,
        errors=errors,
        guardrail_actions=list(set(guardrail_actions)),
    )