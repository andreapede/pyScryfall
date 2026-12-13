"""Analysis and export helpers for lists of Scryfall cards.

This module turns a list of raw card dictionaries (as returned by
:class:`~pyscryfall.client.PyScryfallClient.search_cards`) into something more
useful for players and developers:

* :func:`analyze_cards` – summary statistics (mana curve, rarity, lands, prices);
* :func:`format_analysis` – human-readable text rendering of that summary;
* :func:`cards_to_csv` – spreadsheet-friendly CSV export.

Every function is pure (no I/O, no network), so they are easy to test and can
be reused by both the CLI and the GUI.
"""
import csv
import io
import re
from typing import Any, Dict, List

from .cards import display_name, display_type_line, preferred_price
from .i18n import _

#: Highest mana-curve bucket; anything at or above it is shown as "6+".
_CURVE_MAX = 6

#: Maximum width (in characters) of the mana-curve bars.
_BAR_WIDTH = 30

#: Column order of the CSV export.
CSV_FIELDS = (
    "name", "set", "mana_cost", "cmc", "rarity",
    "colors", "type_line", "usd", "eur", "tix",
)

#: Matches the card type "Land" as a whole word in a type line.
_LAND_RE = re.compile(r"\bland\b", re.IGNORECASE)


def _price(card: Dict, field: str) -> float:
    """Return *card*'s preferred price for *field*, or 0.0 if missing/bad."""
    value = preferred_price(card, field)
    if not value:
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def analyze_cards(cards: List[Dict]) -> Dict[str, Any]:
    """Compute summary statistics for a list of Scryfall card dicts.

    Returned keys:
        ``total``                          – number of cards;
        ``lands``                          – cards whose type line is a land;
        ``mana_curve``                     – ``{bucket: count}``, 0..6 (6 = "6+");
        ``rarities``                       – ``{rarity: count}``;
        ``total_usd`` / ``total_eur`` / ``total_tix`` – summed prices;
        ``avg_cmc``                        – average mana value (0.0 if empty).
    """
    mana_curve: Dict[int, int] = {}
    rarities: Dict[str, int] = {}
    lands = 0
    total_usd = total_eur = total_tix = 0.0
    cmc_sum = 0.0
    cmc_count = 0

    for card in cards:
        if _LAND_RE.search(card.get("type_line") or ""):
            lands += 1

        cmc = card.get("cmc")
        if cmc is not None:
            try:
                cmc_val = float(cmc)
            except (TypeError, ValueError):
                cmc_val = None
            if cmc_val is not None:
                bucket = min(int(cmc_val), _CURVE_MAX)
                mana_curve[bucket] = mana_curve.get(bucket, 0) + 1
                cmc_sum += cmc_val
                cmc_count += 1

        rarity = card.get("rarity") or "unknown"
        rarities[rarity] = rarities.get(rarity, 0) + 1

        total_usd += _price(card, "usd")
        total_eur += _price(card, "eur")
        total_tix += _price(card, "tix")

    return {
        "total": len(cards),
        "lands": lands,
        "mana_curve": mana_curve,
        "rarities": rarities,
        "total_usd": total_usd,
        "total_eur": total_eur,
        "total_tix": total_tix,
        "avg_cmc": (cmc_sum / cmc_count) if cmc_count else 0.0,
    }


def format_analysis(stats: Dict[str, Any]) -> str:
    """Render :func:`analyze_cards` output as a readable text block."""
    lines = [_("List analysis")]
    lines.append(_("Total cards: {n}").format(n=stats["total"]))
    lines.append(_("Lands: {n}").format(n=stats["lands"]))

    lines.append("")
    lines.append(_("Mana curve:"))
    curve = stats["mana_curve"]
    peak = max(curve.values()) if curve else 0
    for bucket in range(_CURVE_MAX + 1):
        count = curve.get(bucket, 0)
        label = str(bucket) if bucket < _CURVE_MAX else "6+"
        bar = "#" * max(1, round(count / peak * _BAR_WIDTH)) if peak and count else ""
        if bar:
            lines.append(f"  {label:>3} | {bar} {count}")
        else:
            lines.append(f"  {label:>3} | {count}")

    lines.append("")
    lines.append(_("Rarities:"))
    for rarity, count in sorted(stats["rarities"].items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"  {rarity}: {count}")

    lines.append("")
    lines.append(_("Prices (sum of listed cards):"))
    lines.append(f"  USD: {stats['total_usd']:.2f}")
    lines.append(f"  EUR: {stats['total_eur']:.2f}")
    lines.append(f"  tix: {stats['total_tix']:.2f}")
    lines.append(_("Average CMC: {v:.2f}").format(v=stats["avg_cmc"]))

    return "\n".join(lines)


def cards_to_csv(cards: List[Dict]) -> str:
    """Render a list of cards as CSV text (spreadsheet-friendly)."""
    buffer = io.StringIO()
    # Use LF line-endings: this text is written via text-mode I/O, which maps
    # newline to the platform separator. The csv default of CRLF would be
    # doubled into CR+CR+LF on Windows.
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_FIELDS)
    for card in cards:
        colors = card.get("colors") or []
        writer.writerow([
            display_name(card),
            card.get("set", ""),
            card.get("mana_cost", "") or "",
            card.get("cmc", ""),
            card.get("rarity", ""),
            "/".join(colors),
            display_type_line(card),
            preferred_price(card, "usd") or "",
            preferred_price(card, "eur") or "",
            preferred_price(card, "tix") or "",
        ])
    return buffer.getvalue()