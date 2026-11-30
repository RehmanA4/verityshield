"""JSONL audit logger for VerityShield."""

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from contextlib import contextmanager

from .models import AuditEntry


class AuditLogger:
    def __init__(self, log_path: Path):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._file = None

    def __enter__(self):
        self._file = open(self.log_path, "a", encoding="utf-8")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._file:
            self._file.close()

    def log(self, entry: AuditEntry) -> None:
        with self._lock:
            if self._file is None:
                self._file = open(self.log_path, "a", encoding="utf-8")
            line = entry.model_dump_json()
            self._file.write(line + "\n")
            self._file.flush()

    def log_stage(
        self,
        stage: str,
        action: str,
        question_id: Optional[str] = None,
        input_data: Optional[Dict[str, Any]] = None,
        output_data: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        entry = AuditEntry(
            stage=stage,
            action=action,
            question_id=question_id,
            input_data=input_data or {},
            output_data=output_data or {},
            metadata=metadata or {},
        )
        self.log(entry)


_global_logger: Optional[AuditLogger] = None


def init_audit_logger(log_path: Path) -> AuditLogger:
    global _global_logger
    _global_logger = AuditLogger(log_path)
    return _global_logger


def get_audit_logger() -> Optional[AuditLogger]:
    return _global_logger


@contextmanager
def audit_context(log_path: Path):
    logger = AuditLogger(log_path)
    try:
        yield logger
    finally:
        logger.__exit__(None, None, None)