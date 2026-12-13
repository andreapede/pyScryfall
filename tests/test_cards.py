import pytest

from pyscryfall.cards import display_name, display_type_line, preferred_price


def test_display_fields_prefer_printed_values():
    card = {
        "name": "Agent Venom",
        "printed_name": "Rhilex the Accursed",
        "type_line": "Legendary Creature — Symbiote Soldier Hero",
        "printed_type_line": "Legendary Creature — Klyntar Soldier",
    }
    assert display_name(card) == "Rhilex the Accursed"
    assert display_type_line(card) == "Legendary Creature — Klyntar Soldier"


def test_display_fields_fall_back_to_oracle_values():
    card = {"name": "Lightning Bolt", "type_line": "Instant"}
    assert display_name(card) == "Lightning Bolt"
    assert display_type_line(card) == "Instant"


@pytest.mark.parametrize(
    "currency, prices, expected",
    [
        ("usd", {"usd": "1.00", "usd_foil": "10.00"}, "1.00"),
        ("usd", {"usd_foil": "2.00", "usd_etched": "20.00"}, "2.00"),
        ("usd", {"usd_etched": "3.00", "usd_glossy": "30.00"}, "3.00"),
        ("usd", {"usd_glossy": "4.00"}, "4.00"),
        ("eur", {"eur": "1.00", "eur_foil": "10.00"}, "1.00"),
        ("eur", {"eur_foil": "2.00", "eur_etched": "20.00"}, "2.00"),
        ("eur", {"eur_etched": "3.00", "eur_glossy": "30.00"}, "3.00"),
        ("eur", {"eur_glossy": "4.00"}, "4.00"),
        ("tix", {"tix": "0.05"}, "0.05"),
        ("usd", {"usd": None, "usd_foil": ""}, None),
    ],
)
def test_preferred_price_uses_one_finish_in_priority_order(currency, prices, expected):
    assert preferred_price({"prices": prices}, currency) == expected
