from typing import Dict, Optional


PRICE_FALLBACKS = {
    "usd": ("usd", "usd_foil", "usd_etched", "usd_glossy"),
    "eur": ("eur", "eur_foil", "eur_etched", "eur_glossy"),
    "tix": ("tix",),
}


def display_name(card: Dict) -> str:
    return card.get("printed_name") or card.get("name") or ""


def display_type_line(card: Dict) -> str:
    return card.get("printed_type_line") or card.get("type_line") or ""


def preferred_price(card: Dict, currency: str) -> Optional[str]:
    prices = card.get("prices") or {}
    for field in PRICE_FALLBACKS[currency]:
        value = prices.get(field)
        if value is not None and value != "":
            return value
    return None
