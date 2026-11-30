"""Safety guardrails: kill switch, timeouts, signal handling."""

import os
import signal
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

from .logging import get_audit_logger


KILL_SWITCH_ENV = "VERITY_KILL"
DEFAULT_TIMEOUT = 300


class KillSwitchActivated(Exception):
    pass


class TimeoutError(Exception):
    pass


def check_kill_switch() -> bool:
    return os.environ.get(KILL_SWITCH_ENV, "0") == "1"


def activate_kill_switch() -> None:
    os.environ[KILL_SWITCH_ENV] = "1"


def deactivate_kill_switch() -> None:
    os.environ[KILL_SWITCH_ENV] = "0"


class TimeoutManager:
    def __init__(self, timeout_seconds: int = DEFAULT_TIMEOUT):
        self.timeout_seconds = timeout_seconds
        self._timer: Optional[threading.Timer] = None
        self._timed_out = False
        self._lock = threading.Lock()

    def start(self) -> None:
        def on_timeout():
            with self._lock:
                self._timed_out = True
            logger = get_audit_logger()
            if logger:
                logger.log_stage(
                    stage="safety",
                    action="timeout",
                    metadata={"timeout_seconds": self.timeout_seconds},
                )
            raise TimeoutError(f"Operation timed out after {self.timeout_seconds}s")

        self._timer = threading.Timer(self.timeout_seconds, on_timeout)
        self._timer.daemon = True
        self._timer.start()

    def cancel(self) -> None:
        if self._timer:
            self._timer.cancel()
            self._timer = None

    def check(self) -> None:
        with self._lock:
            if self._timed_out:
                raise TimeoutError(f"Operation timed out after {self.timeout_seconds}s")
        if check_kill_switch():
            logger = get_audit_logger()
            if logger:
                logger.log_stage(
                    stage="safety",
                    action="kill_switch",
                    metadata={"env": KILL_SWITCH_ENV},
                )
            raise KillSwitchActivated("Kill switch activated via VERITY_KILL=1")


@contextmanager
def timeout_context(seconds: int = DEFAULT_TIMEOUT):
    manager = TimeoutManager(seconds)
    manager.start()
    try:
        yield manager
    finally:
        manager.cancel()


def setup_signal_handlers() -> None:
    def handler(signum, frame):
        logger = get_audit_logger()
        if logger:
            logger.log_stage(
                stage="safety",
                action="signal_received",
                metadata={"signal": signum},
            )
        activate_kill_switch()
        sys.exit(130)

    signal.signal(signal.SIGINT, handler)
    signal.signal(signal.SIGTERM, handler)