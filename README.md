# PyScryfall

[![AI-DECLARATION: copilot](https://img.shields.io/badge/%E4%B7%BC%20AI--DECLARATION-copilot-fee2e2?labelColor=fee2e2)](https://ai-declaration.md)

PyScryfall is a Python wrapper, CLI tool and graphical interface for the
[Scryfall API](https://scryfall.com/docs/api), designed to help Magic: The
Gathering players and developers search for cards, build decklists and filter
sets with ease.

![PyScryfall graphical interface](docs/screenshot.png)

## Features

-   **Advanced Filtering**: Search by Set, Format, Color and Rarity.
-   **Flexible Output**: Decklists (TXT), data exports (CSV or JSON) and a
    built-in list analysis (mana curve, lands, rarities and total prices).
    Human-readable output prefers printed card names and type lines when
    Scryfall provides them; JSON preserves the original API objects.
-   **Finish-Aware Prices**: USD and EUR values fall back from nonfoil to foil,
    etched and glossy prices, using one finish per card in displays and totals.
-   **Interactive Mode**: Guided CLI if no arguments are provided.
-   **Set Catalogue Browser**: Local JSON cache of all Magic sets with a
    searchable/sortable browser — no need to know set codes by heart.
-   **Graphical Interface**: Tkinter GUI with filters, results table, set
    browser and a live Debug log tab.
-   **Verbose Mode**: Detailed logging on the CLI and in the GUI Debug tab.
-   **Bilingual Interface**: English (default) and Italian, via `--lang`,
    the `PYSKYFALL_LANG` environment variable or the GUI language picker.
-   **Robust Client**: Handles pagination, rate limiting and errors
    automatically.
-   **Library Support**: Can be imported and used in other Python projects.

## Installation

From PyPI (the distribution is named `python-scryfall` because the `pyscryfall`
name on PyPI belongs to an unrelated project; the commands and the import
package are still `pyscryfall`):

```bash
pip install python-scryfall
```

Or directly from the source:

```bash
git clone https://github.com/andreapede/pyScryfall.git
cd pyScryfall
pip install .
```

During development, an editable install is recommended so changes take effect
immediately:

```bash
pip install -e .
```

This provides two commands:

-   `pyscryfall` — the command line interface
-   `pyscryfall-gui` — the graphical interface

## Usage

### Command Line Interface (CLI)

Run `pyscryfall` from your terminal.

**Interactive Mode:**
Simply run the command without arguments:
```bash
pyscryfall
```

Inside the interactive mode you can also type `list` to browse the set
catalogue, or `list <term>` to filter it (e.g. `list kamigawa`).

**Search for a Set (Pauper Legal):**
```bash
pyscryfall --set neo --format pauper
```

**Filter by Color and Rarity:**
```bash
pyscryfall --set neo --colors ur --rarity common
```

**Generate a Decklist with 4 Copies:**
```bash
pyscryfall --set neo --format pauper --copies 4 --output my_deck.txt
```

**Export Data to JSON:**
```bash
pyscryfall --set neo --output-format json > neo_cards.json
```

**Export Data to CSV (opens in any spreadsheet):**
```bash
pyscryfall --set neo --format pauper --output-format csv --output neo_deck.csv
```

**Analyze a Decklist (mana curve, lands, rarities and total prices):**
```bash
pyscryfall --set neo --format pauper --analyze
```

**Browse the Set Catalogue:**
```bash
pyscryfall --list-sets                    # all sets (tokens hidden)
pyscryfall --list-sets --search kamigawa  # filter by name or code
pyscryfall --list-sets --type commander   # filter by set type
```

**Verbose Mode:**
```bash
pyscryfall --set neo --format pauper --verbose
```

**Use the Italian Interface:**
```bash
pyscryfall --lang it --list-sets --search kamigawa
```

**Command Line Arguments:**
-   `--set`, `-s`: Set code (e.g., `neo`). Use `--list-sets` to discover codes.
-   `--format`, `-f`: Format legality (e.g., `pauper`, `standard`, `commander`). Default: `pauper`.
-   `--colors`, `-col`: Colors (e.g., `wubrg`, `u`, `r`).
-   `--rarity`, `-r`: Rarity (e.g., `common`, `rare`).
-   `--copies`, `-c`: Number of copies to prefix (0-4).
-   `--unique`: Unique strategy (`cards`, `prints`, `art`). Default: `prints`.
-   `--order`: Sort order (`name`, `set`, etc.). Default: `name`.
-   `--output`, `-o`: Output file path.
-   `--output-format`: Output format (`txt`, `json` or `csv`). Default: `txt`.
-   `--analyze`: Show a list analysis (mana curve, lands, rarities and total prices).
-   `--verbose`, `-v`: Enable verbose logging (request details, pagination, …).
-   `--gui`, `-g`: Open the graphical interface.
-   `--list-sets`: List all Magic sets (code, name, year, type, cards) and exit.
-   `--search TERM`: With `--list-sets`: filter sets by name or code.
-   `--type TYPE`: With `--list-sets`: filter by set type (e.g. `commander`,
    `expansion`, `token`).
-   `--lang`: Interface language (`en` or `it`). Default: `en`.
-   `--version`: Show the program version and exit.

### Set Catalogue Cache

To make set codes easy to find, PyScryfall keeps a local JSON catalogue of all
Magic sets (code, name, year, type, cards) in:

-   Windows: `%LOCALAPPDATA%\pyscryfall\sets.json`
-   Linux/macOS: `~/.local/share/pyscryfall/sets.json` (XDG data dir)

At every startup the cache is loaded from disk and refreshed with **a single
API call** to Scryfall's `/sets` endpoint. New sets are merged in, existing
ones updated — nothing is ever removed, so the cache keeps working offline.
If the refresh fails (e.g. no internet), the local cache is used as-is.

### Graphical Interface

Run `pyscryfall-gui` (or `pyscryfall --gui`). The window offers:

-   **Language picker**: switch between English and Italian at any time; the
    whole interface (and the saved preference) updates immediately.
-   **Filters**: set code (with a "Browse…" browser), format, colors,
    rarity, copies, uniqueness and sort order.
-   **Results table**: sortable columns, save to file or copy to clipboard.
-   **"Browse sets" window**: live-filterable list of all sets; click a column
    header to sort (Year, Name, Type, Cards), click again to reverse the
    direction. Double-click a set to copy its code into the search field.
-   **Debug tab**: live activity log (searches, pagination, set cache
    refresh, errors). With the "Verbose mode" checkbox enabled, also
    detailed DEBUG lines.

### Language / Internationalization (i18n)

The interface is available in **English** (default) and **Italian**. The
language is resolved in this priority order:

1.  Explicit choice: the CLI `--lang` flag or the `launch_gui(language)`
    argument.
2.  The `PYSKYFALL_LANG` environment variable (`en` or `it`).
3.  The language saved by the GUI picker (persisted in
    `%LOCALAPPDATA%\pyscryfall\config.json` on Windows, the XDG data
    directory elsewhere).
4.  English.

```bash
# Italian CLI, even for --help output
pyscryfall --lang it --help

# Italian via environment variable (works for the GUI too)
PYSKYFALL_LANG=it pyscryfall --gui
```

In the GUI, the **Language** dropdown at the top of the filter panel switches
language live and remembers your choice for the next startup.

The same API is available to library users:

```python
from pyscryfall.i18n import set_language, _, available_languages

set_language("it")
print(_("Search"))            # -> "Cerca"
print(available_languages())  # -> {'en': 'English', 'it': 'Italiano'}
```

`_()` falls back to the source string when a translation is missing, so new
UI text works out of the box in English and can be translated later by adding
a single entry to the table in `pyscryfall/i18n.py`.

### Python Library

You can use `pyscryfall` as a library in your own scripts.

```python
from pyscryfall import PyScryfallClient, Format, Rarity

client = PyScryfallClient()

# Search for common blue cards in Kamigawa: Neon Dynasty
cards = client.search_cards(
    set_code="neo",
    format_name=Format.PAUPER,
    colors="u",
    rarity=Rarity.COMMON
)

for card in cards:
    print(f"{card['name']} ({card['set'].upper()})")
```

The set catalogue is also available programmatically:

```python
from pyscryfall.client import PyScryfallClient
from pyscryfall.sets_cache import SetsCache

cache = SetsCache()
if not cache.load():
    cache.refresh(PyScryfallClient())  # one API call, saved to disk
for s in cache.search("kamigawa"):
    print(s["code"], s["name"], s["year"])
```

## Development

To install dependencies for development (including tests):

```bash
pip install .[dev]
```

To run tests:

```bash
pytest
```

## Credits & Disclaimer

PyScryfall is an **unofficial fan-made** tool that queries the
[Scryfall API](https://scryfall.com/api) to browse Magic: The Gathering cards.

- Card data and imagery provided by [Scryfall](https://scryfall.com).
- **Magic: The Gathering** is a trademark of **Wizards of the Coast LLC**.
- PyScryfall is not produced by, or endorsed by, Scryfall or Wizards of the Coast.
- The MIT license covers the source code only; card data and all Magic: The
  Gathering intellectual property belong to their respective owners.

## License

MIT — see [LICENSE](LICENSE).

Original work by Andrea Pede.