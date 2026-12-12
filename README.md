# PyScryfall

PyScryfall is a Python wrapper, CLI tool and graphical interface for the
[Scryfall API](https://scryfall.com/docs/api), designed to help Magic: The
Gathering players and developers search for cards, build decklists and filter
sets with ease.

This project is a refactored and improved version of the original `pyScryfall`
script, now available as a proper Python package.

## Features

-   **Advanced Filtering**: Search by Set, Format, Color and Rarity.
-   **Flexible Output**: Generate decklists (TXT) or data exports (JSON).
-   **Interactive Mode**: Guided CLI if no arguments are provided.
-   **Set Catalogue Browser**: Local JSON cache of all Magic sets with a
    searchable/sortable browser — no need to know set codes by heart.
-   **Graphical Interface**: Tkinter GUI with filters, results table, set
    browser and a live Debug log tab.
-   **Verbose Mode**: Detailed logging on the CLI and in the GUI Debug tab.
-   **Robust Client**: Handles pagination, rate limiting and errors
    automatically.
-   **Library Support**: Can be imported and used in other Python projects.

## Installation

You can install PyScryfall directly from the source:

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

**Command Line Arguments:**
-   `--set`, `-s`: Set code (e.g., `neo`). Use `--list-sets` to discover codes.
-   `--format`, `-f`: Format legality (e.g., `pauper`, `standard`, `commander`).
-   `--colors`, `-col`: Colors (e.g., `wubrg`, `u`, `r`).
-   `--rarity`, `-r`: Rarity (e.g., `common`, `rare`).
-   `--copies`, `-c`: Number of copies to prefix (0-4).
-   `--unique`: Unique strategy (`cards`, `prints`, `art`). Default: `prints`.
-   `--order`: Sort order (`name`, `set`, etc.). Default: `name`.
-   `--output`, `-o`: Output file path.
-   `--output-format`: Output format (`txt` or `json`).
-   `--verbose`, `-v`: Enable verbose logging (request details, pagination, …).
-   `--gui`, `-g`: Open the graphical interface.
-   `--list-sets`: List all Magic sets (code, name, year, type, cards) and exit.
-   `--search TERM`: With `--list-sets`: filter sets by name or code.
-   `--type TYPE`: With `--list-sets`: filter by set type (e.g. `commander`,
    `expansion`, `token`).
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

-   **Filters**: set code (with a "Sfoglia…" browser), format, colors,
    rarity, copies, uniqueness and sort order.
-   **Results table**: sortable columns, save to file or copy to clipboard.
-   **"Sfoglia set" window**: live-filterable list of all sets; click a column
    header to sort (Anno, Nome, Tipo, Carte), click again to reverse the
    direction. Double-click a set to copy its code into the search field.
-   **Debug tab**: live activity log (searches, pagination, set cache
    refresh, errors). With the "Modalità verbose" checkbox enabled, also
    detailed DEBUG lines.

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

## License

Attribution-Only License.
Original work by Andrea Pede. Refactored by Jules.