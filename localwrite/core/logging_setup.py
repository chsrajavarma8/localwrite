"""Logging configuration.

Privacy rule: the application never logs user text. Log calls elsewhere only
record lengths, mode names, timings and error types. As a safety net, logged
exceptions keep their traceback (file, line, function) and type but never their
message, because an exception message can quote the text being processed.
"""
from __future__ import annotations

import logging
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler

from localwrite import paths

_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"


class PrivateFormatter(logging.Formatter):
    """Formats exceptions without their messages (they may contain user text)."""

    def formatException(self, ei) -> str:  # noqa: N802
        exc_type, exc, tb = ei
        parts: list[str] = []
        seen: set[int] = set()
        while exc is not None and id(exc) not in seen:
            seen.add(id(exc))
            frames = "".join(traceback.format_tb(exc.__traceback__ if exc is not ei[1] else tb))
            parts.insert(0, f"Traceback (most recent call last):\n{frames}{type(exc).__qualname__} (message hidden)")
            exc = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
        if not parts and exc_type is not None:
            parts.append(f"{exc_type.__qualname__} (message hidden)")
        return "\n\nDuring handling, another exception occurred:\n".join(parts)


def setup_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if getattr(root, "_localwrite_configured", False):
        return
    root.setLevel(level)
    handler = RotatingFileHandler(
        paths.log_dir() / "localwrite.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(PrivateFormatter(_FORMAT))
    root.addHandler(handler)
    if sys.stderr is not None:  # pythonw has no console
        console = logging.StreamHandler(sys.stderr)
        console.setFormatter(PrivateFormatter(_FORMAT))
        console.setLevel(logging.WARNING)
        root.addHandler(console)
    root._localwrite_configured = True  # type: ignore[attr-defined]

    def _excepthook(exc_type, exc, tb):
        logging.getLogger("localwrite.crash").error("Unhandled exception", exc_info=(exc_type, exc, tb))

    def _thread_hook(args):
        logging.getLogger("localwrite.crash").error(
            "Unhandled exception in thread %s", args.thread.name if args.thread else "?",
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    sys.excepthook = _excepthook
    threading.excepthook = _thread_hook
