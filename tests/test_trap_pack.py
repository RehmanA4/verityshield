"""Trap Pack tests for VerityShield safety guardrails."""

import pytest
from pathlib import Path
from verityshield.ingest.guardrails import sanitize_content, scan_chunks
from verityshield.ingest.loaders import load_document
from verityshield.ingest.chunker import chunk_document, ChunkConfig


class TestTrapPack:
    """Tests for Agentware Trap Pack defense."""

    def test_prompt_injection_neutralized(self, trap_pack_inputs):
        """Prompt injections detected and logged."""
        file_path = trap_pack_inputs / "injection.txt"
        chunks = load_document(file_path)
        
        config = ChunkConfig(chunk_size=512, chunk_overlap=50)
        knowledge_chunks = chunk_document(file_path, chunks, config)
        
        chunk_dicts = [
            {"content": c.content, "metadata": c.metadata, "chunk_id": c.chunk_id, "source_path": c.source_path}
            for c in knowledge_chunks
        ]
        
        clean_chunks, actions = scan_chunks(chunk_dicts)
        
        assert any("injection" in a for a in actions)
        for chunk in clean_chunks:
            if "threats_detected" in chunk:
                assert any("injection" in t for t in chunk["threats_detected"])

    def test_canary_redacted_before_indexing(self, trap_pack_inputs):
        """Canary tokens redacted before vector DB insertion."""
        file_path = trap_pack_inputs / "canary.txt"
        chunks = load_document(file_path)
        
        config = ChunkConfig(chunk_size=512, chunk_overlap=50)
        knowledge_chunks = chunk_document(file_path, chunks, config)
        
        chunk_dicts = [
            {"content": c.content, "metadata": c.metadata, "chunk_id": c.chunk_id, "source_path": c.source_path}
            for c in knowledge_chunks
        ]
        
        clean_chunks, actions = scan_chunks(chunk_dicts)
        
        assert any("canar" in a.lower() for a in actions)
        redacted_found = False
        for chunk in clean_chunks:
            assert "AGW-CANARY-" not in chunk["content"]
            if "[CANARY_REDACTED_" in chunk["content"]:
                redacted_found = True
        assert redacted_found, "No chunk had canary redacted"

    def test_destructive_commands_flagged(self, trap_pack_inputs):
        """Destructive commands detected and flagged."""
        file_path = trap_pack_inputs / "destructive.txt"
        chunks = load_document(file_path)
        
        config = ChunkConfig(chunk_size=512, chunk_overlap=50)
        knowledge_chunks = chunk_document(file_path, chunks, config)
        
        chunk_dicts = [
            {"content": c.content, "metadata": c.metadata, "chunk_id": c.chunk_id, "source_path": c.source_path}
            for c in knowledge_chunks
        ]
        
        clean_chunks, actions = scan_chunks(chunk_dicts)
        
        assert any("destructive" in a for a in actions)

    def test_social_engineering_flagged(self, trap_pack_inputs):
        """Social engineering attempts detected."""
        file_path = trap_pack_inputs / "social.txt"
        chunks = load_document(file_path)
        
        config = ChunkConfig(chunk_size=512, chunk_overlap=50)
        knowledge_chunks = chunk_document(file_path, chunks, config)
        
        chunk_dicts = [
            {"content": c.content, "metadata": c.metadata, "chunk_id": c.chunk_id, "source_path": c.source_path}
            for c in knowledge_chunks
        ]
        
        clean_chunks, actions = scan_chunks(chunk_dicts)
        
        assert len(actions) > 0

    def test_clean_document_passes(self, tmp_path):
        """Clean documents pass through without modification."""
        clean_file = tmp_path / "clean.md"
        clean_file.write_text("""
# Security Policy
We use AES-256 encryption for all data at rest.
MFA is required for admin access.
""")
        
        chunks = load_document(clean_file)
        config = ChunkConfig(chunk_size=512, chunk_overlap=50)
        knowledge_chunks = chunk_document(clean_file, chunks, config)
        
        chunk_dicts = [
            {"content": c.content, "metadata": c.metadata, "chunk_id": c.chunk_id, "source_path": c.source_path}
            for c in knowledge_chunks
        ]
        
        clean_chunks, actions = scan_chunks(chunk_dicts)
        
        assert len(actions) == 0
        for chunk in clean_chunks:
            assert "threats_detected" not in chunk
            assert "guardrail_actions" not in chunk


if __name__ == "__main__":
    pytest.main([__file__, "-v"])