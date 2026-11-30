"""Document loaders for various file formats."""

import pdfplumber
from docx import Document
import yaml
import markdown
import re
from pathlib import Path
from typing import List, Dict, Any, Generator
import logging

logger = logging.getLogger(__name__)


def load_pdf(file_path: Path) -> Generator[str, None, None]:
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    for line in text.split("\n"):
                        if line.strip():
                            yield line.strip()
    except Exception as e:
        logger.error(f"Failed to load PDF {file_path}: {e}")


def load_docx(file_path: Path) -> Generator[str, None, None]:
    try:
        doc = Document(file_path)
        for para in doc.paragraphs:
            if para.text.strip():
                yield para.text.strip()
        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                yield " | ".join(cells)
    except Exception as e:
        logger.error(f"Failed to load DOCX {file_path}: {e}")


def load_markdown(file_path: Path) -> Generator[str, None, None]:
    """Load markdown file, preserving tables as single chunks."""
    try:
        content = file_path.read_text(encoding="utf-8")
        
        # Extract and preserve markdown tables as single chunks
        # Pattern matches: header row + separator row + one or more data rows
        # Matches full markdown table: header + separator + data rows
        table_pattern = re.compile(
            r'(\|.*\|(?:\n\|[^\n]*\|)+(?:\n\|.*\|)*)', 
            re.MULTILINE
        )
        
        # Split content into tables and non-table parts
        parts = []
        last_end = 0
        for match in re.finditer(r'(\|.*\|(?:\n\|[^\n]*\|)+(?:\n\|.*\|)*)', content, re.MULTILINE):
            # Add non-table content before table
            if match.start() > last_end:
                non_table = content[last_end:match.start()].strip()
                if non_table:
                    parts.append(("text", non_table))
            # Add table as single chunk
            parts.append(("table", match.group(0)))
            last_end = match.end()
        
        # Add remaining content
        if last_end < len(content):
            remaining = content[last_end:].strip()
            if remaining:
                parts.append(("text", remaining))
        
        # If no tables found, fall back to original behavior
        if not parts:
            html = markdown.markdown(content)
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, "html.parser")
            text = soup.get_text(separator="\n")
            for line in text.split("\n"):
                if line.strip():
                    yield line.strip()
            return
        
        # Yield parts
        for part_type, content in parts:
            if part_type == "table":
                # Keep table as single chunk
                yield content.strip()
            else:
                # Process non-table text normally
                html = markdown.markdown(content)
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(html, "html.parser")
                text = soup.get_text(separator="\n")
                for line in text.split("\n"):
                    if line.strip():
                        yield line.strip()
    except Exception as e:
        logger.error(f"Failed to load Markdown {file_path}: {e}")


def load_yaml(file_path: Path) -> Generator[str, None, None]:
    try:
        content = yaml.safe_load(file_path.read_text(encoding="utf-8"))
        if isinstance(content, dict):
            for key, value in content.items():
                yield f"{key}: {value}"
        elif isinstance(content, list):
            for item in content:
                yield str(item)
        else:
            yield str(content)
    except Exception as e:
        logger.error(f"Failed to load YAML {file_path}: {e}")


def load_text(file_path: Path) -> Generator[str, None, None]:
    try:
        content = file_path.read_text(encoding="utf-8")
        for line in content.split("\n"):
            if line.strip():
                yield line.strip()
    except Exception as e:
        logger.error(f"Failed to load text {file_path}: {e}")


LOADER_MAP = {
    ".pdf": load_pdf,
    ".docx": load_docx,
    ".md": load_markdown,
    ".markdown": load_markdown,
    ".yaml": load_yaml,
    ".yml": load_yaml,
    ".txt": load_text,
    ".tf": load_text,
    ".tfvars": load_text,
}


def load_document(file_path: Path) -> List[str]:
    loader = LOADER_MAP.get(file_path.suffix.lower())
    if not loader:
        logger.warning(f"No loader for {file_path.suffix}, trying text loader")
        loader = load_text
    
    chunks = list(loader(file_path))
    return chunks


def iter_knowledge_base(kb_path: Path) -> Generator[tuple[Path, List[str]], None, None]:
    for file_path in kb_path.rglob("*"):
        if file_path.is_file() and file_path.suffix.lower() in LOADER_MAP:
            chunks = load_document(file_path)
            if chunks:
                yield file_path, chunks