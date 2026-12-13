"""Tests for the local sets cache (merge, persistence, search)."""

import json

import pytest

from pyscryfall.sets_cache import SetsCache, _parse_year


class FakeClient:
    """Minimal stand-in for PyScryfallClient.get_sets()."""

    def __init__(self, sets):
        self._sets = sets

    def get_sets(self):
        return self._sets


def make_raw(code, name, released_at, set_type="expansion", card_count=100):
    return {
        "code": code,
        "name": name,
        "released_at": released_at,
        "set_type": set_type,
        "card_count": card_count,
    }


def test_parse_year():
    assert _parse_year("2022-02-18") == 2022
    assert _parse_year(None) is None
    assert _parse_year("") is None
    assert _parse_year("abcd-01-01") is None


def test_refresh_appends_new_sets_only(tmp_path):
    path = tmp_path / "sets.json"
    cache = SetsCache(path=path)

    cache.refresh(FakeClient([
        make_raw("neo", "Kamigawa: Neon Dynasty", "2022-02-18", card_count=287),
    ]))
    assert len(cache) == 1

    # Next run: old set still present, a new one added.
    cache2 = SetsCache(path=path)
    assert cache2.load() is True
    added = cache2.refresh(FakeClient([
        make_raw("neo", "Kamigawa: Neon Dynasty", "2022-02-18", card_count=287),
        make_raw("snc", "Streets of New Capenna", "2022-04-29", card_count=281),
    ]))
    assert added == 1
    assert len(cache2) == 2
    assert cache2.get("NEO")["cards"] == 287  # code lookup is case-insensitive


def test_persistence_roundtrip(tmp_path):
    path = tmp_path / "sets.json"
    cache = SetsCache(path=path)
    cache.refresh(FakeClient([
        make_raw("neo", "Kamigawa: Neon Dynasty", "2022-02-18"),
        make_raw("mid", "Innistrad: Midnight Hunt", "2021-09-24"),
    ]))

    reloaded = SetsCache(path=path)
    assert reloaded.load() is True
    assert len(reloaded) == 2
    # Stored sorted by year, with the five documented fields.
    data = json.loads(path.read_text(encoding="utf-8"))
    assert [s["code"] for s in data["sets"]] == ["mid", "neo"]
    assert set(data["sets"][0]) == {"code", "name", "year", "type", "cards"}
    assert data["sets"][0]["year"] == 2021


def test_load_missing_or_corrupt_file(tmp_path):
    cache = SetsCache(path=tmp_path / "nope.json")
    assert cache.load() is False

    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    cache2 = SetsCache(path=bad)
    assert cache2.load() is False


def test_search_filters(tmp_path):
    cache = SetsCache(path=tmp_path / "sets.json")
    cache.refresh(FakeClient([
        make_raw("neo", "Kamigawa: Neon Dynasty", "2022-02-18", "expansion"),
        make_raw("snc", "Streets of New Capenna", "2022-04-29", "expansion"),
        make_raw("cmr", "Commander Legends", "2020-11-20", "commander"),
        make_raw("neo_token", "Kamigawa Tokens", "2022-02-18", "token"),
    ]))

    # Newest first (within the same year, ordered by code descending).
    assert [s["code"] for s in cache.search()] == ["snc", "neo_token", "neo", "cmr"]
    # Free text on name.
    assert [s["code"] for s in cache.search("capenna")] == ["snc"]
    # Free text on code.
    assert [s["code"] for s in cache.search("neo")] == ["neo_token", "neo"]
    # Type filter.
    assert [s["code"] for s in cache.search(set_type="commander")] == ["cmr"]
    # Combined filters.
    assert cache.search("kamigawa", "expansion")[0]["code"] == "neo"


def test_refresh_survives_save_failure(tmp_path, monkeypatch):
    # A failing disk write (read-only folder, full disk, permissions, ...)
    # must not make the catalogue unusable: the data is already merged in
    # memory, so browsing keeps working even without a successful save.
    cache = SetsCache(path=tmp_path / "sets.json")

    def boom():
        raise OSError("disk full")

    monkeypatch.setattr(cache, "save", boom)
    added = cache.refresh(FakeClient([
        make_raw("neo", "Kamigawa: Neon Dynasty", "2022-02-18"),
    ]))
    assert added == 1
    assert len(cache) == 1  # in-memory catalogue retained despite the save error
    assert cache.get("neo")["cards"] == 100