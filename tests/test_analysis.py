"""Tests for the analysis and CSV export helpers."""
import csv
import io

import pytest

from pyscryfall.analysis import analyze_cards, format_analysis, cards_to_csv


SAMPLE = [
    {"name": "Lightning Bolt", "set": "ths", "mana_cost": "{R}", "cmc": 1.0,
     "rarity": "common", "colors": ["R"], "type_line": "Instant",
     "prices": {"usd": "0.50", "eur": "0.40", "tix": "0.01"}},
    {"name": "Forest", "set": "ths", "mana_cost": "", "cmc": 0.0,
     "rarity": "common", "colors": [], "type_line": "Basic Land — Forest",
     "prices": {"usd": None, "eur": None, "tix": None}},
    {"name": "Grizzly Bears", "set": "ths", "mana_cost": "{1}{G}", "cmc": 2.0,
     "rarity": "common", "colors": ["G"], "type_line": "Creature — Bear",
     "prices": {"usd": "0.10", "eur": "0.08", "tix": "0.01"}},
    {"name": "Planeswalker X", "set": "ths", "mana_cost": "{X}{X}", "cmc": 2.0,
     "rarity": "mythic rare", "colors": [], "type_line": "Planeswalker",
     "prices": {"usd": "10.00", "eur": "8.00", "tix": "1.00"}},
]


def test_analyze_cards_totals():
    stats = analyze_cards(SAMPLE)
    assert stats["total"] == 4
    assert stats["lands"] == 1  # Forest


def test_analyze_cards_mana_curve():
    stats = analyze_cards(SAMPLE)
    curve = stats["mana_curve"]
    assert curve.get(0) == 1  # Forest
    assert curve.get(1) == 1  # Lightning Bolt
    assert curve.get(2) == 2  # Grizzly Bears + Planeswalker X


def test_analyze_cards_rarities():
    stats = analyze_cards(SAMPLE)
    assert stats["rarities"]["common"] == 3
    assert stats["rarities"]["mythic rare"] == 1


def test_analyze_cards_prices():
    stats = analyze_cards(SAMPLE)
    assert abs(stats["total_usd"] - 10.60) < 1e-9
    assert abs(stats["total_eur"] - 8.48) < 1e-9
    assert abs(stats["total_tix"] - 1.02) < 1e-9


def test_analyze_cards_uses_one_fallback_price_per_card():
    cards = [
        {"prices": {"usd": "1.00", "usd_foil": "10.00",
                    "eur": "1.00", "eur_foil": "10.00", "tix": "0.10"}},
        {"prices": {"usd_foil": "2.00", "usd_etched": "20.00",
                    "eur_foil": "2.00", "eur_etched": "20.00", "tix": "0.10"}},
        {"prices": {"usd_etched": "3.00", "usd_glossy": "30.00",
                    "eur_etched": "3.00", "eur_glossy": "30.00", "tix": "0.10"}},
        {"prices": {"usd_glossy": "4.00", "eur_glossy": "4.00", "tix": "0.10"}},
    ]
    stats = analyze_cards(cards)
    assert stats["total_usd"] == pytest.approx(10.00)
    assert stats["total_eur"] == pytest.approx(10.00)
    assert stats["total_tix"] == pytest.approx(0.40)


def test_analyze_cards_avg_cmc():
    stats = analyze_cards(SAMPLE)
    # (1 + 0 + 2 + 2) / 4 = 1.25
    assert abs(stats["avg_cmc"] - 1.25) < 1e-9


def test_analyze_cards_empty():
    stats = analyze_cards([])
    assert stats["total"] == 0
    assert stats["avg_cmc"] == 0.0
    assert stats["mana_curve"] == {}


def test_analyze_cards_missing_fields():
    stats = analyze_cards([{"name": "No data"}])
    assert stats["total"] == 1
    assert stats["lands"] == 0
    assert stats["rarities"]["unknown"] == 1


def test_format_analysis_contains_sections():
    text = format_analysis(analyze_cards(SAMPLE))
    assert "List analysis" in text
    assert "Mana curve:" in text
    assert "Rarities:" in text
    assert "Prices" in text
    assert "Average CMC" in text


def test_cards_to_csv_header_and_rows():
    text = cards_to_csv(SAMPLE)
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == ["name", "set", "mana_cost", "cmc", "rarity",
                       "colors", "type_line", "usd", "eur", "tix"]
    assert rows[1][0] == "Lightning Bolt"
    assert rows[1][5] == "R"  # colors joined
    # Forest has no prices -> empty strings
    forest = next(r for r in rows if r[0] == "Forest")
    assert forest[7] == "" and forest[8] == "" and forest[9] == ""


def test_cards_to_csv_uses_printed_fields_and_fallback_prices():
    card = {
        "name": "Agent Venom",
        "printed_name": "Rhilex the Accursed",
        "type_line": "Legendary Creature — Symbiote Soldier Hero",
        "printed_type_line": "Legendary Creature — Klyntar Soldier",
        "prices": {"usd_etched": "3.00", "eur_foil": "2.00", "tix": "0.05"},
    }
    rows = list(csv.reader(io.StringIO(cards_to_csv([card]))))
    assert rows[1][0] == "Rhilex the Accursed"
    assert rows[1][6] == "Legendary Creature — Klyntar Soldier"
    assert rows[1][7:10] == ["3.00", "2.00", "0.05"]


def test_cards_to_csv_empty():
    text = cards_to_csv([])
    rows = list(csv.reader(io.StringIO(text)))
    assert len(rows) == 1  # header only


def test_cards_to_csv_uses_lf_line_endings():
    # Regression: csv.writer defaults to CRLF, which text-mode writers would
    # double into CR+CR+LF on Windows. The export must contain no carriage
    # returns so the platform layer can emit correct line endings.
    text = cards_to_csv(SAMPLE)
    assert "\r" not in text