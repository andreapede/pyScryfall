"""Local cache of the Magic: The Gathering sets catalogue.

Scryfall exposes the full set list through a single endpoint
(``GET /sets``), and sets are only ever *added* to the game in
chronological order -- never removed. The cache can therefore be refreshed
at startup with one API call that simply merges in any new sets discovered
since the previous run.

The cache is stored as JSON in a platform-specific user directory:

- Windows: ``%LOCALAPPDATA%\\pyscryfall\\sets.json``
- macOS:   ``~/Library/Application Support/pyscryfall/sets.json``
- Linux:   ``$XDG_DATA_HOME/pyscryfall/sets.json`` (or ``~/.local/share``)

Each cached entry contains the five most useful fields: ``code``, ``name``,
``year``, ``type`` and ``cards``.
"""

import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

CACHE_VERSION = 1


def get_cache_dir() -> Path:
    """Return the platform-specific directory that stores the cache."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA",
                                   str(Path.home() / "AppData" / "Local")))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME",
                                   str(Path.home() / ".local" / "share")))
    return base / "pyscryfall"


def _parse_year(released_at: Optional[str]) -> Optional[int]:
    """Extract the year from an ISO date string like '2022-02-18'."""
    if released_at and len(released_at) >= 4 and released_at[:4].isdigit():
        return int(released_at[:4])
    return None


class SetsCache:
    """In-memory + on-disk cache of all Magic sets."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else get_cache_dir() / "sets.json"
        self.sets: Dict[str, Dict] = {}
        self.updated_at: Optional[str] = None

    # ------------------------------------------------------------ persistence

    def load(self) -> bool:
        """Load the cache from disk. Returns True if usable data was found."""
        try:
            with open(self.path, encoding="utf-8") as handle:
                data = json.load(handle)
            self.sets = {entry["code"]: entry for entry in data.get("sets", [])}
            self.updated_at = data.get("updated_at")
            return bool(self.sets)
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def save(self) -> None:
        """Atomically persist the cache to disk."""
        payload = {
            "version": CACHE_VERSION,
            "updated_at": self.updated_at,
            "count": len(self.sets),
            "sets": sorted(self.sets.values(),
                           key=lambda s: (s.get("year") or 0, s["code"])),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(".json.tmp")
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=1)
        os.replace(tmp_path, self.path)

    # ---------------------------------------------------------------- refresh

    def refresh(self, client) -> int:
        """Fetch the full set list from Scryfall and merge it into the cache.

        Sets are never removed from Scryfall, so existing entries are kept
        (refreshed in place, in case metadata changed) and only brand new
        codes are appended. One API call is enough.

        Returns:
            The number of newly added sets.
        """
        raw_sets = client.get_sets()
        added = 0
        for raw in raw_sets:
            code = (raw.get("code") or "").strip().lower()
            if not code:
                continue
            entry = {
                "code": code,
                "name": raw.get("name") or "",
                "year": _parse_year(raw.get("released_at")),
                "type": raw.get("set_type") or "",
                "cards": raw.get("card_count") or 0,
            }
            if code not in self.sets:
                added += 1
            self.sets[code] = entry
        self.updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            self.save()
        except OSError as exc:
            # Persistence is best-effort. The catalogue has already been
            # merged in memory, so browsing must keep working even when the
            # cache cannot be written to disk (read-only folder, full disk,
            # permission errors, ...).
            logger.warning("Could not persist sets cache (%s); "
                           "continuing with the in-memory catalogue.", exc)
        logger.info("Sets cache refreshed: %d sets total, %d new.",
                    len(self.sets), added)
        return added

    # ---------------------------------------------------------------- queries

    def get(self, code: str) -> Optional[Dict]:
        """Return a single set by code (case-insensitive), or None."""
        return self.sets.get(code.strip().lower())

    def search(self, term: str = "", set_type: str = "") -> List[Dict]:
        """Filter sets by free text (name or code) and/or set type.

        Results are sorted newest first.
        """
        term = term.strip().lower()
        set_type = set_type.strip().lower()
        results = []
        for entry in self.sets.values():
            if set_type and entry.get("type", "").lower() != set_type:
                continue
            if term and term not in entry["name"].lower() and term not in entry["code"]:
                continue
            results.append(entry)
        results.sort(key=lambda s: (s.get("year") or 0, s["code"]), reverse=True)
        return results

    def __len__(self) -> int:
        return len(self.sets)