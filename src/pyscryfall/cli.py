import argparse
import logging
import sys
import json
from pathlib import Path
from typing import Dict, Any, List, Optional

from . import __version__
from .client import PyScryfallClient, ScryfallError
from .i18n import available_languages, _, resolve_language, set_language
from .models import Format, Rarity
from .sets_cache import SetsCache
from .analysis import analyze_cards, format_analysis, cards_to_csv
from .cards import display_name

def validate_colors(value: str) -> str:
    """Validate color string."""
    valid_colors = set('wubrg')
    if not value:
        return ""
    value = value.lower()
    if not set(value).issubset(valid_colors):
        raise argparse.ArgumentTypeError(
            _("Invalid colors. Use combinations of: w, u, b, r, g"))
    return value

def validate_copies(value: str) -> int:
    """Validate number of copies."""
    try:
        ivalue = int(value)
        if 0 <= ivalue <= 4:
            return ivalue
        raise ValueError
    except ValueError:
        raise argparse.ArgumentTypeError(
            _("{value} is not in range [0-4]").format(value=value))

def parse_format(value: str) -> Format:
    """Parse format case-insensitively."""
    try:
        return Format(value.lower())
    except ValueError:
        valid = ", ".join([f.value for f in Format])
        raise argparse.ArgumentTypeError(
            _("Invalid format: {value}. Valid: {valid}").format(value=value, valid=valid))

def parse_rarity(value: str) -> Rarity:
    """Parse rarity case-insensitively."""
    try:
        return Rarity(value.lower())
    except ValueError:
        valid = ", ".join([r.value for r in Rarity])
        raise argparse.ArgumentTypeError(
            _("Invalid rarity: {value}. Valid: {valid}").format(value=value, valid=valid))

def format_sets_table(sets: List[Dict]) -> str:
    """Render a list of cached sets as an aligned text table."""
    headers = (_("CODE"), _("NAME"), _("YEAR"), _("TYPE"), _("CARDS"))
    rows = [
        (s["code"].upper(), s["name"], str(s.get("year") or "?"),
         s.get("type", ""), str(s.get("cards", 0)))
        for s in sets
    ]
    widths = [max(len(str(r[i])) for r in [headers] + rows) for i in range(len(headers))]
    lines = []
    for row in [headers] + rows:
        lines.append("  ".join(str(cell).ljust(widths[i])
                               for i, cell in enumerate(row)).rstrip())
    return "\n".join(lines)


def load_sets_cache(verbose: bool = False) -> SetsCache:
    """Load the local sets cache, refreshing it with a single API call.

    Sets are only ever added to Scryfall, so the refresh just merges in new
    entries. If the network is unavailable an existing cache is still used;
    only when no cache exists at all is the error fatal.
    """
    cache = SetsCache()
    had_cache = cache.load()
    try:
        cache.refresh(PyScryfallClient(verbose=verbose))
        if verbose:
            print(_("Sets cache updated: {n} sets (last refresh: {ts})")
                  .format(n=len(cache), ts=cache.updated_at), file=sys.stderr)
    except ScryfallError as exc:
        if not had_cache:
            raise
        print(_("Warning: using cached set list (refresh failed: {exc})")
              .format(exc=exc), file=sys.stderr)
    return cache


def list_sets(search_term: str = "", set_type: str = "", verbose: bool = False) -> None:
    """Print the set catalogue (token sets are hidden unless requested)."""
    cache = load_sets_cache(verbose=verbose)
    if not set_type:
        # Token sets are not useful for card searches; hide them by default.
        sets = [s for s in cache.search(search_term) if s.get("type") != "token"]
    else:
        sets = cache.search(search_term, set_type)
    if not sets:
        print(_("No sets matched the given filters."), file=sys.stderr)
        sys.exit(1)
    print(format_sets_table(sets))
    print("\n" + _("{n} sets shown (cache last updated: {ts})")
          .format(n=len(sets), ts=cache.updated_at))


def get_interactive_input() -> Dict[str, Any]:
    """Get input parameters interactively."""
    print("\n" + _("Welcome to PyScryfall!"))
    print("-" * 40)

    # Set
    set_code = input(_("Enter set code (e.g. neo), or 'list' to browse sets: ")).strip()
    while set_code.split(" ", 1)[0].lower() in ("list", "l", "?"):
        # Show the cached catalogue, optionally filtered by the rest of the input.
        filter_term = set_code.split(" ", 1)[1] if " " in set_code else ""
        try:
            cache = load_sets_cache()
        except ScryfallError as exc:
            print(_("Could not load the set list: {exc}").format(exc=exc))
            set_code = input(_("Enter set code (e.g. neo), or 'list' to browse sets: ")).strip()
            continue
        shown = [s for s in cache.search(filter_term) if s.get("type") != "token"][:30]
        if shown:
            print(format_sets_table(shown))
            print(_("(showing 30 newest matches — refine with: list <term>)"))
        else:
            print(_("No sets matched."))
        set_code = input(_("Enter set code (e.g. neo), or 'list' to browse sets: ")).strip()

    # Format
    print("\n" + _("Available formats:"))
    formats = list(Format)
    for i, fmt in enumerate(formats, 1):
        print(f"{i}. {fmt.value}")
    
    while True:
        choice = input("\n" + _("Select format number (default: pauper): ")).strip()
        if not choice:
            format_name = Format.PAUPER
            break
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(formats):
                format_name = formats[idx]
                break
        except ValueError:
            pass
        print(_("Please enter a valid format number."))

    # Copies
    while True:
        choice = input("\n" + _("Enter number of copies (0-4, default: 0): ")).strip()
        if not choice:
            copies = 0
            break
        try:
            copies = validate_copies(choice)
            break
        except argparse.ArgumentTypeError as e:
            print(e)

    # Colors
    while True:
        choice = input("\n" + _("Enter colors to filter (w,u,b,r,g or empty for all): ")).strip()
        if not choice:
            colors = None
            break
        try:
            colors = validate_colors(choice)
            break
        except argparse.ArgumentTypeError as e:
            print(e)

    # Rarity
    # We didn't have interactive rarity in main.py, but let's add it as it's a new feature
    print("\n" + _("Available rarities (optional):"))
    rarities = list(Rarity)
    for i, rar in enumerate(rarities, 1):
        print(f"{i}. {rar.value}")
    
    rarity = None
    while True:
        choice = input("\n" + _("Select rarity number (empty for any): ")).strip()
        if not choice:
            break
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(rarities):
                rarity = rarities[idx]
                break
        except ValueError:
            pass
        print(_("Please enter a valid rarity number."))

    # Output
    output_path = input("\n" + _("Enter output file path (or empty for console only): ")).strip()
    
    # Verbose (accept both "y" and the Italian "s" for sì)
    verbose = input("\n" + _("Enable verbose mode? (y/n, default: n): ")).lower().startswith(("y", "s"))

    return {
        'set': set_code,
        'format': format_name,
        'copies': copies,
        'colors': colors,
        'rarity': rarity,
        'output': output_path,
        'verbose': verbose,
        # Defaults for others not in interactive mode yet
        'unique': 'prints',
        'order': 'name',
        'output_format': 'txt',
        'analyze': False
    }

def setup_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=_("Fetch Magic: The Gathering cards from Scryfall API."),
        epilog="Example: pyscryfall --set neo --format pauper --copies 4"
    )
    parser.add_argument("--set", "-s", help=_("Set code (e.g., neo)"))
    parser.add_argument("--format", "-f", type=parse_format, help=_("Game format"), default=Format.PAUPER)
    parser.add_argument("--copies", "-c", type=validate_copies, default=0, help=_("Number of copies (0-4)"))
    parser.add_argument("--colors", "-col", type=validate_colors, help=_("Colors (wubrg)"))
    parser.add_argument("--rarity", "-r", type=parse_rarity, help=_("Card rarity"))
    parser.add_argument("--unique", default="prints", help=_("Unique strategy (cards, prints, etc.)"))
    parser.add_argument("--order", default="name", help=_("Sort order"))
    parser.add_argument("--output", "-o", help=_("Output file path"))
    parser.add_argument("--output-format", choices=["txt", "json", "csv"], default="txt", help=_("Output format"))
    parser.add_argument("--analyze", action="store_true",
                        help=_("Show a list analysis (mana curve, rarity, lands and total prices)"))
    parser.add_argument("--verbose", "-v", action="store_true", help=_("Enable verbose logging"))
    parser.add_argument("--gui", "-g", action="store_true", help=_("Open the graphical interface"))
    parser.add_argument("--list-sets", action="store_true",
                        help=_("List all Magic sets (code, name, year, type, cards) and exit"))
    parser.add_argument("--search", metavar="TERM", default="",
                        help=_("With --list-sets: filter sets by name or code"))
    parser.add_argument("--type", dest="set_type", metavar="TYPE", default="",
                        help=_("With --list-sets: filter by set type (e.g. commander, expansion, token)"))
    parser.add_argument("--lang", choices=list(available_languages()),
                        help=_("Interface language (en, it)"))
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    return parser

def _preselect_language(argv: List[str]) -> None:
    """Apply ``--lang`` before the parser is built, so that ``--help``
    output is printed in the requested language too."""
    for i, arg in enumerate(argv):
        value = None
        if arg in ("--lang",) and i + 1 < len(argv):
            value = argv[i + 1]
        elif arg.startswith("--lang="):
            value = arg.split("=", 1)[1]
        if value:
            code = value.strip().lower()[:2]
            if code in available_languages():
                set_language(code)
                return

def main():
    set_language(resolve_language())
    _preselect_language(sys.argv[1:])

    parser = setup_parser()
    args = parser.parse_args()

    if args.lang:
        set_language(args.lang)

    if args.gui:
        from .gui import launch_gui
        launch_gui(args.lang)  # explicit --lang beats env/saved config
        return

    if args.list_sets:
        try:
            list_sets(search_term=args.search, set_type=args.set_type,
                      verbose=args.verbose)
        except ScryfallError as exc:
            print(_("Error: {message}").format(message=exc), file=sys.stderr)
            sys.exit(1)
        return

    # Interactive mode if no set provided
    if not args.set:
        params = get_interactive_input()
    else:
        params = {
            'set': args.set,
            'format': args.format,
            'copies': args.copies,
            'colors': args.colors,
            'rarity': args.rarity,
            'unique': args.unique,
            'order': args.order,
            'output': args.output,
            'output_format': args.output_format,
            'analyze': args.analyze,
            'verbose': args.verbose
        }

    client = PyScryfallClient(verbose=params['verbose'])

    try:
        cards = client.search_cards(
            set_code=params['set'],
            format_name=params['format'],
            colors=params['colors'],
            rarity=params['rarity'],
            unique=params['unique'],
            order=params['order']
        )

        # Output logic
        if params['verbose']:
            print(_("Found {n} cards.").format(n=len(cards)))

        if params.get('analyze'):
            print(format_analysis(analyze_cards(cards)), file=sys.stderr)
            print(file=sys.stderr)

        if params['output_format'] == 'json':
            output_content = json.dumps(cards, indent=2)
        elif params['output_format'] == 'csv':
            output_content = cards_to_csv(cards)
        else:
            # TXT Decklist format
            lines = []
            for card in cards:
                set_name = card.get('set', '').upper()
                name = display_name(card) or 'Unknown'
                if params['copies'] > 0:
                    lines.append(f"{params['copies']} {name} ({set_name})")
                else:
                    lines.append(f"{name} ({set_name})")
            output_content = "\n".join(lines)

        # Print to console
        print(output_content)

        # Save to file
        if params['output']:
            out_path = Path(params['output'])
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(output_content, encoding='utf-8')
            print(_("Saved results to {path}").format(path=out_path))

    except ScryfallError as e:
        print(_("Error: {message}").format(message=e), file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(_("Unexpected error: {message}").format(message=e), file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
