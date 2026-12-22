"""Logs never contain user text - not even inside exception messages."""
import logging

from localwrite.core.logging_setup import PrivateFormatter

SECRET = "my very private sentence about Zanzibar-7731"


def _format(exc_info) -> str:
    record = logging.LogRecord("t", logging.ERROR, __file__, 1, "Correction failed unexpectedly", None, exc_info)
    return PrivateFormatter("%(levelname)s %(message)s").format(record)


def test_exception_message_is_hidden_but_traceback_kept():
    def fails():
        raise ValueError(f"could not handle {SECRET!r}")

    try:
        fails()
    except ValueError:
        import sys
        out = _format(sys.exc_info())
    assert SECRET not in out
    assert "Correction failed unexpectedly" in out
    assert "ValueError (message hidden)" in out
    assert "in fails" in out  # the traceback is still useful for debugging


def test_chained_exception_messages_are_hidden():
    try:
        try:
            raise KeyError(SECRET)
        except KeyError as inner:
            raise RuntimeError(f"wrapped: {SECRET}") from inner
    except RuntimeError:
        import sys
        out = _format(sys.exc_info())
    assert SECRET not in out
    assert "KeyError (message hidden)" in out and "RuntimeError (message hidden)" in out
