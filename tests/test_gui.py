"""Tests for GUI helpers: Debug-tab log handler and queue behaviour."""
import logging
import queue
from unittest import mock

import pytest

from pyscryfall import gui as gui_mod
from pyscryfall.gui import _DebugLogHandler, PyScryfallGUI

try:  # tkinter may be unavailable on headless CI runners.
    import tkinter as tk
except ImportError:  # pragma: no cover
    tk = None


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


def test_build_output_uses_printed_name():
    app = PyScryfallGUI.__new__(PyScryfallGUI)
    app.cards = [{
        "name": "Agent Venom",
        "printed_name": "Rhilex the Accursed",
        "set": "om1",
    }]
    app.last_params = {"copies": 0, "output_format": "txt"}
    assert app.build_output() == "Rhilex the Accursed (OM1)"


@pytest.fixture
def hidden_root():
    """A Tk root that is never shown; skips when tkinter/display is absent."""
    if tk is None:
        pytest.skip("tkinter not installed")
    try:
        root = tk.Tk()
    except Exception:
        pytest.skip("tkinter display unavailable")
    root.withdraw()  # keep the window hidden so it never occupies the screen
    yield root
    root.destroy()
    # Remove any Debug-tab handler the GUI attached to the pyscryfall logger.
    py_logger = logging.getLogger("pyscryfall")
    py_logger.handlers = [h for h in py_logger.handlers
                          if not isinstance(h, _DebugLogHandler)]


@pytest.mark.skipif(tk is None, reason="tkinter not installed")
def test_sets_error_does_not_reset_search_state(hidden_root):
    # A set-catalogue load failure must not be confused with a card-search
    # completion: it must not clear _searching or re-enable the Search button
    # while a search worker may still be running (Codex review, PR #1).
    with mock.patch.object(PyScryfallGUI, "_load_sets_cache", lambda self: None), \
            mock.patch.object(gui_mod, "messagebox"):
        app = PyScryfallGUI(hidden_root)

        # Simulate an in-progress card search.
        app._searching = True
        app.search_button.configure(state=tk.DISABLED)

        # A set-loading failure is reported but must not disturb the search.
        app._msg_queue.put(("sets_error", "set list failed", None))
        app._poll_queue()
        assert app._searching is True
        assert app.search_button.instate(["disabled"])

        # Contrast: a card-search error (kind "error") MUST reset the state.
        app._msg_queue.put(("error", "search failed", None))
        app._poll_queue()
        assert app._searching is False
        assert not app.search_button.instate(["disabled"])