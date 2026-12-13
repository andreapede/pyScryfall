"""Lightweight internationalization (i18n) for PyScryfall.

English strings are the source keys: ``_("Search")`` returns the translation
for the active language, falling back to the source string (English) when a
translation is missing or the language is unknown.

Language resolution order (see :func:`resolve_language`):

1. explicit argument (CLI ``--lang`` flag)
2. ``PYSKYFALL_LANG`` environment variable
3. language saved by the GUI in the local config file
4. ``"en"`` (default — English is the base language of the project)
"""
import json
import os
from pathlib import Path
from typing import Dict, Optional

from .sets_cache import get_cache_dir

#: Supported language codes, in priority order for display.
SUPPORTED_LANGUAGES = ("en", "it")

#: Endonyms shown in language pickers (conventionally untranslated).
LANGUAGE_LABELS = {"en": "English", "it": "Italiano"}

#: Translation tables keyed by the English source string.
TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "it": {
        # ---- CLI: validators and table -------------------------------
        "Invalid colors. Use combinations of: w, u, b, r, g":
            "Colori non validi. Usa combinazioni di: w, u, b, r, g",
        "{value} is not in range [0-4]":
            "{value} non è nell'intervallo [0-4]",
        "Invalid format: {value}. Valid: {valid}":
            "Formato non valido: {value}. Validi: {valid}",
        "Invalid rarity: {value}. Valid: {valid}":
            "Rarità non valida: {value}. Valide: {valid}",
        "CODE": "CODICE",
        "NAME": "NOME",
        "YEAR": "ANNO",
        "TYPE": "TIPO",
        "CARDS": "CARTE",
        # ---- CLI: sets catalogue --------------------------------------
        "Sets cache updated: {n} sets (last refresh: {ts})":
            "Cache dei set aggiornata: {n} set (ultimo refresh: {ts})",
        "Warning: using cached set list (refresh failed: {exc})":
            "Attenzione: uso la lista dei set in cache (refresh fallito: {exc})",
        "No sets matched the given filters.":
            "Nessun set corrisponde ai filtri indicati.",
        "{n} sets shown (cache last updated: {ts})":
            "{n} set mostrati (cache aggiornata il: {ts})",
        # ---- CLI: interactive mode ------------------------------------
        "Welcome to PyScryfall!":
            "Benvenuto in PyScryfall!",
        "Enter set code (e.g. neo), or 'list' to browse sets: ":
            "Inserisci il codice set (es. neo), oppure 'list' per sfogliare i set: ",
        "Could not load the set list: {exc}":
            "Impossibile caricare la lista dei set: {exc}",
        "(showing 30 newest matches — refine with: list <term>)":
            "(mostro i 30 risultati più recenti — affina con: list <termine>)",
        "No sets matched.":
            "Nessun set corrisponde.",
        "Available formats:":
            "Formati disponibili:",
        "Select format number (default: pauper): ":
            "Seleziona il numero del formato (predefinito: pauper): ",
        "Please enter a valid format number.":
            "Inserisci un numero di formato valido.",
        "Enter number of copies (0-4, default: 0): ":
            "Inserisci il numero di copie (0-4, predefinito: 0): ",
        "Enter colors to filter (w,u,b,r,g or empty for all): ":
            "Inserisci i colori per il filtro (w,u,b,r,g o vuoto per tutti): ",
        "Available rarities (optional):":
            "Rarità disponibili (opzionale):",
        "Select rarity number (empty for any): ":
            "Seleziona il numero della rarità (vuoto per tutte): ",
        "Please enter a valid rarity number.":
            "Inserisci un numero di rarità valido.",
        "Enter output file path (or empty for console only): ":
            "Inserisci il percorso del file di output (o vuoto per sola console): ",
        "Enable verbose mode? (y/n, default: n): ":
            "Attivare la modalità verbose? (s/n, predefinito: n): ",
        # ---- CLI: argparse --------------------------------------------
        "Fetch Magic: The Gathering cards from Scryfall API.":
            "Scarica carte di Magic: The Gathering dall'API di Scryfall.",
        "Set code (e.g., neo)":
            "Codice set (es. neo)",
        "Game format":
            "Formato di gioco",
        "Number of copies (0-4)":
            "Numero di copie (0-4)",
        "Colors (wubrg)":
            "Colori (wubrg)",
        "Card rarity":
            "Rarità della carta",
        "Unique strategy (cards, prints, etc.)":
            "Strategia di unicità (cards, prints, ecc.)",
        "Sort order":
            "Ordinamento",
        "Output file path":
            "Percorso del file di output",
        "Output format":
            "Formato di output",
        "Enable verbose logging":
            "Attiva il logging dettagliato",
        "Open the graphical interface":
            "Apri l'interfaccia grafica",
        "List all Magic sets (code, name, year, type, cards) and exit":
            "Elenca tutti i set di Magic (codice, nome, anno, tipo, carte) ed esci",
        "With --list-sets: filter sets by name or code":
            "Con --list-sets: filtra i set per nome o codice",
        "With --list-sets: filter by set type (e.g. commander, expansion, token)":
            "Con --list-sets: filtra per tipo di set (es. commander, expansion, token)",
        "Interface language (en, it)":
            "Lingua dell'interfaccia (en, it)",
        # ---- CLI: results ---------------------------------------------
        "Found {n} cards.":
            "Trovate {n} carte.",
        "Saved results to {path}":
            "Risultati salvati in {path}",
        "Error: {message}":
            "Errore: {message}",
        "Unexpected error: {message}":
            "Errore imprevisto: {message}",
        # ---- GUI: window and filters -----------------------------------
        "PyScryfall — search cards from Scryfall":
            "PyScryfall — cerca carte da Scryfall",
        "Search filters":
            "Filtri di ricerca",
        "Language:":
            "Lingua:",
        "Set (e.g. neo):":
            "Set (es. neo):",
        "Browse…":
            "Sfoglia…",
        "Format:":
            "Formato:",
        "Rarity (empty = all):":
            "Rarità (vuoto = tutte):",
        "Colors (empty = all):":
            "Colori (vuoto = tutti):",
        "Copies per card (0-4):":
            "Copie per carta (0–4):",
        "Uniqueness:":
            "Unicità:",
        "Sort by:":
            "Ordina per:",
        "Output format:":
            "Formato output:",
        "Text (.txt)":
            "Testo (.txt)",
        "Verbose mode":
            "Modalità verbose",
        "Search":
            "Cerca",
        "Clear results":
            "Pulisci risultati",
        # ---- GUI: results tab ------------------------------------------
        "Results":
            "Risultati",
        "Save to file…":
            "Salva su file…",
        "Copy to clipboard":
            "Copia negli appunti",
        "{} cards":
            "{} carte",
        "Name": "Nome",
        "Mana cost": "Costo",
        "Rarity": "Rarità",
        "Price $": "Prezzo $",
        # ---- GUI: set browser columns -----------------------------------
        "Code": "Codice",
        "Year": "Anno",
        "Type": "Tipo",
        "Cards": "Carte",
        # ---- GUI: debug tab ---------------------------------------------
        "Debug":
            "Debug",
        "Activity log — info always visible, details with «Verbose mode»:":
            "Log di attività — info sempre visibili, dettagli con «Modalità verbose»:",
        "Clear":
            "Pulisci",
        "Debug log started.":
            "Log di debug avviato.",
        # ---- GUI: status bar and dialogs --------------------------------
        "Ready.":
            "Pronto.",
        "Set list updated: {n} sets":
            "Lista set aggiornata: {n} set",
        " ({n} new)":
            " ({n} nuovi)",
        "Offline: using the set cache ({n} sets, refresh failed: {exc})":
            "Offline: uso la cache dei set ({n} set, refresh fallito: {exc})",
        "Set list is loading, please try again in a moment.":
            "Lista set in caricamento, riprova tra un momento.",
        "Set list unavailable (empty cache and refresh failed).":
            "Lista set non disponibile (cache vuota e aggiornamento fallito).",
        "Browse sets":
            "Sfoglia set",
        "Filter (name or code):":
            "Filtra (nome o codice):",
        "Select":
            "Seleziona",
        "Enter a set code (e.g. 'neo').":
            "Inserisci un codice set (es. 'neo').",
        "tkinter not available: reinstall Python with the tcl/tk option.":
            "tkinter non disponibile: reinstalla Python con l'opzione tcl/tk.",
        "Invalid format: {value}":
            "Formato non valido: {value}",
        "Copies must be between 0 and 4.":
            "Le copie devono essere comprese tra 0 e 4.",
        "Searching…":
            "Ricerca in corso…",
        "Found {n} cards for set {set_code} ({format}).":
            "Trovate {n} carte per il set {set_code} ({format}).",
        "Results cleared.":
            "Risultati puliti.",
        "No results to save.":
            "Nessun risultato da salvare.",
        "Text":
            "Testo",
        "Save results":
            "Salva risultati",
        "Could not save the file: {exc}":
            "Impossibile salvare il file: {exc}",
        "Saved to {path}":
            "Salvato in {path}",
        "Results saved to:\n{path}":
            "Risultati salvati in:\n{path}",
        "Results copied to clipboard.":
            "Risultati copiati negli appunti.",
        "tkinter not available: reinstall Python with the tcl/tk option.":
            "tkinter non disponibile: reinstalla Python con l'opzione tcl/tk.",
        # ---- GUI: about / credits ------------------------------------
        "Help":
            "Aiuto",
        "About PyScryfall…":
            "Informazioni su PyScryfall…",
        "About PyScryfall":
            "Informazioni su PyScryfall",
        "Credits & Disclaimer":
            "Crediti e note legali",
        "Card data and imagery provided by Scryfall (scryfall.com).":
            "Dati e immagini delle carte forniti da Scryfall (scryfall.com).",
        "Magic: The Gathering is a trademark of Wizards of the Coast LLC.":
            "Magic: The Gathering è un marchio di Wizards of the Coast LLC.",
        "PyScryfall is not produced by, or endorsed by, Scryfall or Wizards of the Coast.":
            "PyScryfall non è prodotto né approvato da Scryfall o da Wizards of the Coast.",
        "The MIT license covers the source code only; card data belongs to its respective owners.":
            "La licenza MIT copre solo il codice sorgente; i dati delle carte appartengono ai rispettivi proprietari.",
        "Close":
            "Chiudi",
        # ---- List analysis & CSV export -------------------------------
        "Show a list analysis (mana curve, rarity, lands and total prices)":
            "Mostra un'analisi della lista (curva manna, rarità, terre e prezzi totali)",
        "List analysis":
            "Analisi della lista",
        "Total cards: {n}":
            "Carte totali: {n}",
        "Lands: {n}":
            "Terre: {n}",
        "Mana curve:":
            "Curva manna:",
        "Rarities:":
            "Rarità:",
        "Prices (sum of listed cards):":
            "Prezzi (somma delle carte elencate):",
        "Average CMC: {v:.2f}":
            "CMC medio: {v:.2f}",
    },
}

_current_language = "en"

#: Test hook: when set, config is read/written here instead of the real path.
_config_path_override: Optional[Path] = None


def available_languages() -> Dict[str, str]:
    """Return ``{code: endonym}`` for every supported language."""
    return dict(LANGUAGE_LABELS)


def set_language(code: str) -> None:
    """Activate *code* as the interface language.

    Raises:
        ValueError: if *code* is not a supported language.
    """
    global _current_language
    code = (code or "").strip().lower()[:2]
    if code not in SUPPORTED_LANGUAGES:
        raise ValueError(
            f"Unsupported language: {code!r} "
            f"(supported: {', '.join(SUPPORTED_LANGUAGES)})")
    _current_language = code


def get_language() -> str:
    """Return the active language code."""
    return _current_language


def _(text: str) -> str:
    """Translate *text* (an English source string) into the active language."""
    if _current_language == "en":
        return text
    return TRANSLATIONS.get(_current_language, {}).get(text, text)


# ------------------------------------------------------------------ config

def get_config_path() -> Path:
    """Return the path of the small JSON config file (language preference)."""
    if _config_path_override is not None:
        return _config_path_override
    return get_cache_dir() / "config.json"


def load_saved_language() -> Optional[str]:
    """Return the language saved in the config file, or None if unusable."""
    try:
        with open(get_config_path(), encoding="utf-8") as handle:
            data = json.load(handle)
        code = str(data.get("language", "")).strip().lower()[:2]
        if code in SUPPORTED_LANGUAGES:
            return code
    except (OSError, ValueError, TypeError):
        pass
    return None


def save_language(code: str) -> None:
    """Persist *code* as the preferred language (best effort)."""
    try:
        path = get_config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"language": code}, handle)
    except OSError:
        pass


def resolve_language(explicit: Optional[str] = None) -> str:
    """Determine the interface language.

    Priority: *explicit* argument, ``PYSKYFALL_LANG`` environment variable,
    language saved by the GUI, finally English.
    """
    if explicit:
        code = explicit.strip().lower()[:2]
        if code in SUPPORTED_LANGUAGES:
            return code
    env = os.environ.get("PYSKYFALL_LANG", "").strip().lower()[:2]
    if env in SUPPORTED_LANGUAGES:
        return env
    saved = load_saved_language()
    if saved:
        return saved
    return "en"