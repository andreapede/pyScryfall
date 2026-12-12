"""Tests for GUI helpers (Debug tab log handler)."""
import logging
import queue

from pyscryfall.gui import _DebugLogHandler


def _make_record(level=logging.INFO, msg="hello"):
    return logging.LogRecord(
        name="pyscryfall.test", level=level, pathname=__file__, lineno=1,
        msg=msg, args=(), exc_info=None,
    )


def test_debug_log_handler_forwards_formatted_records():
    q = queue.Queue()
    handler = _DebugLogHandler(q)
    logger = logging.getLogger("pyscryfall.test")
    logger.handlers = [handler]
    logger.setLevel(logging.DEBUG)
    try:
        logger.info("hello %s", "world")
        kind, payload, _ = q.get_nowait()
        assert kind == "debug_log"
        assert payload.endswith("INFO    hello world")
        # Formatted with a timestamp prefix (HH:MM:SS).
        assert len(payload.split("  ", 1)[0]) == 8
    finally:
        logger.handlers = []


def test_debug_log_handler_respects_logger_level():
    q = queue.Queue()
    handler = _DebugLogHandler(q)
    logger = logging.getLogger("pyscryfall.test")
    logger.handlers = [handler]
    logger.setLevel(logging.ERROR)
    try:
        logger.debug("dropped")
        logger.error("kept")
        kind, payload, _ = q.get_nowait()
        assert kind == "debug_log"
        assert "kept" in payload
        assert q.empty()
    finally:
        logger.handlers = []