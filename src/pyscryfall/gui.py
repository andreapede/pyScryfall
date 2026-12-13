"""Graphical user interface for PyScryfall (tkinter)."""

import logging
import queue
import threading
from pathlib import Path
from typing import Optional

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
except ImportError:  # pragma: no cover
    tk = None  # type: ignore

from . import __version__
from .cards import display_name, display_type_line, preferred_price
from .client import PyScryfallClient, ScryfallError
from .i18n import (LANGUAGE_LABELS, _, get_language, resolve_language,
                   save_language, set_language)
from .models import Format, Rarity
from .sets_cache import SetsCache

COLORS = [
    ("W", "w"),
    ("U", "u"),
    ("B", "b"),
    ("R", "r"),
    ("G", "g"),
]

UNIQUE_OPTIONS = ["prints", "cards", "art"]
ORDER_OPTIONS = [
    "name", "set", "released", "rarity", "color", "cmc",
    "power", "toughness", "usd", "tix", "eur", "edhrec", "artist",
]

COLUMNS = ("name", "mana_cost", "type_line", "rarity", "set", "usd")
# English source strings used as i18n keys for the column headings.
COLUMN_TITLE_KEYS = ("Name", "Mana cost", "Type", "Rarity", "Set", "Price $")
COLUMN_WIDTHS = (220, 90, 220, 90, 70, 80)


class _DebugLogHandler(logging.Handler):
    """Forward log records to the Debug tab through the message queue.

    Formatting happens in the emitting (possibly worker) thread; the text
    widget is only touched on the main thread when the queue is polled,
    so records may originate from any thread.
    """

    def __init__(self, msg_queue: "queue.Queue") -> None:
        super().__init__(level=logging.DEBUG)
        self.setFormatter(logging.Formatter(
            "%(asctime)s  %(levelname)-7s %(message)s", datefmt="%H:%M:%S"))
        self._msg_queue = msg_queue

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._msg_queue.put(("debug_log", self.format(record), None))
        except Exception:  # pragma: no cover
            self.handleError(record)


class PyScryfallGUI:
    """Main window of the PyScryfall GUI."""

    def __init__(self, root: "tk.Tk") -> None:
        self.root = root
        self.root.title(_("PyScryfall — search cards from Scryfall"))
        self.root.geometry("1100x700")
        self.root.minsize(900, 560)

        # The GUI manages its own logging (Debug tab). Make sure
        # logging.basicConfig() inside the client stays a no-op instead of
        # attaching a stderr handler that is invisible (or None under pythonw).
        logging.getLogger().addHandler(logging.NullHandler())

        self.cards: list = []
        self.last_params: Optional[dict] = None
        self._msg_queue: "queue.Queue" = queue.Queue()
        self._searching = False
        # Zero-argument callables that re-render translatable text; run
        # when the user switches language from the picker.
        self._i18n_updaters: list = []

        # Sets catalogue: loaded from the local JSON cache and refreshed
        # with a single API call in the background at every startup.
        self.sets_cache = SetsCache()
        self._sets_ready = threading.Event()
        threading.Thread(target=self._load_sets_cache, daemon=True).start()

        self._build_statusbar()
        self._build_filters()
        self._build_results()
        self._build_menu()

        # Capture pyscryfall activity into the Debug tab: INFO-level lines
        # always, DEBUG details when verbose mode is enabled.
        py_logger = logging.getLogger("pyscryfall")
        py_logger.addHandler(_DebugLogHandler(self._msg_queue))
        py_logger.setLevel(logging.DEBUG)

        self.root.after(100, self._poll_queue)

    # ------------------------------------------------------------------ UI

    def _l10n(self, widget, key: str, option: str = "text") -> None:
        """Set a widget's text from a translatable key and register it for
        live re-translation when the language changes."""
        widget.configure(**{option: _(key)})
        self._i18n_updaters.append(
            lambda w=widget, k=key, o=option: w.configure(**{o: _(k)}))

    def _build_filters(self) -> None:
        frame = ttk.LabelFrame(self.root, text="Search filters", padding=10)
        self._l10n(frame, "Search filters")
        frame.pack(side=tk.LEFT, fill=tk.Y, padx=(10, 5), pady=10)

        row = 0
        lang_label = ttk.Label(frame, text="Language:")
        lang_label.grid(row=row, column=0, sticky="w")
        self._l10n(lang_label, "Language:")
        self.language_var = tk.StringVar(value=LANGUAGE_LABELS[get_language()])
        lang_box = ttk.Combobox(frame, textvariable=self.language_var, width=14,
                                state="readonly", values=list(LANGUAGE_LABELS.values()))
        lang_box.grid(row=row, column=1, sticky="ew", pady=2)
        lang_box.bind("<<ComboboxSelected>>", self._on_language_change)
        row += 1

        self.set_var = tk.StringVar()
        set_label = ttk.Label(frame, text="Set (e.g. neo):")
        set_label.grid(row=row, column=0, sticky="w")
        self._l10n(set_label, "Set (e.g. neo):")
        set_entry_frame = ttk.Frame(frame)
        set_entry_frame.grid(row=row, column=1, sticky="ew", pady=2)
        ttk.Entry(set_entry_frame, textvariable=self.set_var, width=10).pack(
            side=tk.LEFT, fill=tk.X, expand=True)
        browse_btn = ttk.Button(set_entry_frame, text="Browse…", width=8,
                                command=self._browse_sets)
        browse_btn.pack(side=tk.LEFT, padx=(4, 0))
        self._l10n(browse_btn, "Browse…")
        row += 1

        self.format_var = tk.StringVar(value=Format.PAUPER.value)
        fmt_label = ttk.Label(frame, text="Format:")
        fmt_label.grid(row=row, column=0, sticky="w")
        self._l10n(fmt_label, "Format:")
        ttk.Combobox(
            frame, textvariable=self.format_var, width=14, state="readonly",
            values=[f.value for f in Format],
        ).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        self.rarity_var = tk.StringVar(value="")
        rarity_values = [""] + [r.value for r in Rarity]
        rarity_label = ttk.Label(frame, text="Rarity (empty = all):")
        rarity_label.grid(row=row, column=0, sticky="w")
        self._l10n(rarity_label, "Rarity (empty = all):")
        ttk.Combobox(
            frame, textvariable=self.rarity_var, width=14, state="readonly",
            values=rarity_values,
        ).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        colors_label = ttk.Label(frame, text="Colors (empty = all):")
        colors_label.grid(row=row, column=0, sticky="w")
        self._l10n(colors_label, "Colors (empty = all):")
        color_frame = ttk.Frame(frame)
        color_frame.grid(row=row, column=1, sticky="w", pady=2)
        self.color_vars = {}
        for i, (label, code) in enumerate(COLORS):
            var = tk.BooleanVar(value=False)
            self.color_vars[code] = var
            ttk.Checkbutton(color_frame, text=label, variable=var).grid(
                row=0, column=i, padx=2)
        row += 1

        self.copies_var = tk.IntVar(value=0)
        copies_label = ttk.Label(frame, text="Copies per card (0-4):")
        copies_label.grid(row=row, column=0, sticky="w")
        self._l10n(copies_label, "Copies per card (0-4):")
        ttk.Spinbox(frame, from_=0, to=4, textvariable=self.copies_var, width=4).grid(
            row=row, column=1, sticky="w", pady=2)
        row += 1

        self.unique_var = tk.StringVar(value="prints")
        unique_label = ttk.Label(frame, text="Uniqueness:")
        unique_label.grid(row=row, column=0, sticky="w")
        self._l10n(unique_label, "Uniqueness:")
        ttk.Combobox(
            frame, textvariable=self.unique_var, width=14, state="readonly",
            values=UNIQUE_OPTIONS,
        ).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        self.order_var = tk.StringVar(value="name")
        order_label = ttk.Label(frame, text="Sort by:")
        order_label.grid(row=row, column=0, sticky="w")
        self._l10n(order_label, "Sort by:")
        ttk.Combobox(
            frame, textvariable=self.order_var, width=14, state="readonly",
            values=ORDER_OPTIONS,
        ).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        self.output_format_var = tk.StringVar(value="txt")
        of_label = ttk.Label(frame, text="Output format:")
        of_label.grid(row=row, column=0, sticky="w")
        self._l10n(of_label, "Output format:")
        of_frame = ttk.Frame(frame)
        of_frame.grid(row=row, column=1, sticky="w", pady=2)
        txt_radio = ttk.Radiobutton(of_frame, text="Text (.txt)",
                                    variable=self.output_format_var, value="txt")
        txt_radio.grid(row=0, column=0)
        self._l10n(txt_radio, "Text (.txt)")
        ttk.Radiobutton(of_frame, text="JSON", variable=self.output_format_var,
                        value="json").grid(row=0, column=1, padx=6)
        row += 1

        ttk.Separator(frame).grid(row=row, column=0, columnspan=2, sticky="ew", pady=6)
        row += 1

        self.verbose_var = tk.BooleanVar(value=False)
        verbose_check = ttk.Checkbutton(frame, text="Verbose mode",
                                        variable=self.verbose_var)
        verbose_check.grid(row=row, column=0, columnspan=2, sticky="w")
        self._l10n(verbose_check, "Verbose mode")
        row += 1

        self.search_button = ttk.Button(frame, text="Search", command=self.on_search)
        self.search_button.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self._l10n(self.search_button, "Search")
        row += 1

        self.clear_button = ttk.Button(frame, text="Clear results", command=self.on_clear)
        self.clear_button.grid(row=row, column=0, columnspan=2, sticky="ew", pady=4)
        self._l10n(self.clear_button, "Clear results")

        frame.columnconfigure(1, weight=1)

    def _build_results(self) -> None:
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                           padx=(5, 10), pady=10)

        # --- Tab 1: card results -------------------------------------
        results_tab = ttk.Frame(self.notebook)
        self.notebook.add(results_tab, text=_("Results"))
        self._i18n_updaters.append(
            lambda t=results_tab: self.notebook.tab(t, text=_("Results")))

        toolbar = ttk.Frame(results_tab)
        toolbar.pack(side=tk.TOP, fill=tk.X, pady=(0, 5))
        self.save_button = ttk.Button(toolbar, text="Save to file…", command=self.on_save)
        self.save_button.pack(side=tk.LEFT)
        self._l10n(self.save_button, "Save to file…")
        self.copy_button = ttk.Button(toolbar, text="Copy to clipboard",
                                      command=self.on_copy)
        self.copy_button.pack(side=tk.LEFT, padx=6)
        self._l10n(self.copy_button, "Copy to clipboard")
        self.count_label = ttk.Label(toolbar, text="")
        self.count_label.pack(side=tk.RIGHT)
        self._i18n_updaters.append(self._update_count_label)
        self._update_count_label()

        table_frame = ttk.Frame(results_tab)
        table_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(table_frame, columns=COLUMNS, show="headings")
        for col, key, width in zip(COLUMNS, COLUMN_TITLE_KEYS, COLUMN_WIDTHS):
            self.tree.heading(col, text=_(key))
            self.tree.column(col, width=width, anchor="w")

        y_scroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        x_scroll = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        # --- Tab 2: debug log ----------------------------------------
        debug_tab = ttk.Frame(self.notebook)
        self.notebook.add(debug_tab, text=_("Debug"))
        self._i18n_updaters.append(
            lambda t=debug_tab: self.notebook.tab(t, text=_("Debug")))

        debug_toolbar = ttk.Frame(debug_tab)
        debug_toolbar.pack(side=tk.TOP, fill=tk.X, pady=(0, 5))
        debug_label = ttk.Label(
            debug_toolbar,
            text="Activity log — info always visible, details with «Verbose mode»:")
        debug_label.pack(side=tk.LEFT)
        self._l10n(debug_label,
                   "Activity log — info always visible, details with «Verbose mode»:")
        clear_debug_btn = ttk.Button(debug_toolbar, text="Clear",
                                     command=self._clear_debug)
        clear_debug_btn.pack(side=tk.RIGHT)
        self._l10n(clear_debug_btn, "Clear")

        text_frame = ttk.Frame(debug_tab)
        text_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.debug_text = tk.Text(
            text_frame, wrap=tk.NONE, state=tk.DISABLED,
            background="#1e1e1e", foreground="#d4d4d4",
            insertbackground="#d4d4d4", font=("Consolas", 9),
        )
        y_scroll = ttk.Scrollbar(text_frame, orient=tk.VERTICAL,
                                 command=self.debug_text.yview)
        x_scroll = ttk.Scrollbar(text_frame, orient=tk.HORIZONTAL,
                                 command=self.debug_text.xview)
        self.debug_text.configure(yscrollcommand=y_scroll.set,
                                  xscrollcommand=x_scroll.set)
        self.debug_text.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        text_frame.rowconfigure(0, weight=1)
        text_frame.columnconfigure(0, weight=1)

        self._append_debug(_("Debug log started."))

    def _build_statusbar(self) -> None:
        self.status_var = tk.StringVar(value=_("Ready."))
        self.status_bar = ttk.Label(self.root, textvariable=self.status_var, anchor="w",
                                    relief=tk.SUNKEN, padding=(6, 3))
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def _build_menu(self) -> None:
        """Menu bar with the About / credits dialog."""
        menubar = tk.Menu(self.root)
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label=_("About PyScryfall…"),
                              command=self._show_about)
        menubar.add_cascade(label=_("Help"), menu=help_menu)
        self.root.config(menu=menubar)
        # Re-translate the menu labels when the language changes.
        self._i18n_updaters.append(
            lambda m=menubar: m.entryconfigure(0, label=_("Help")))
        self._i18n_updaters.append(
            lambda h=help_menu: h.entryconfigure(0, label=_("About PyScryfall…")))

    def _show_about(self) -> None:
        """Show the version, credits and the legal disclaimer."""
        win = tk.Toplevel(self.root)
        win.title(_("About PyScryfall"))
        win.transient(self.root)
        win.resizable(False, False)
        frame = ttk.Frame(win, padding=(18, 16))
        frame.pack(fill=tk.BOTH, expand=True)
        ttk.Label(frame, text=f"PyScryfall {__version__}",
                  font=("TkDefaultFont", 12, "bold")).pack(anchor="w")
        ttk.Label(frame, text=_("Credits & Disclaimer")).pack(
            anchor="w", pady=(10, 4))
        disclaimer = (
            _("Card data and imagery provided by Scryfall (scryfall.com)."),
            _("Magic: The Gathering is a trademark of Wizards of the Coast LLC."),
            _("PyScryfall is not produced by, or endorsed by, "
              "Scryfall or Wizards of the Coast."),
            _("The MIT license covers the source code only; card data "
              "belongs to its respective owners."),
        )
        for line in disclaimer:
            ttk.Label(frame, text="• " + line, wraplength=440,
                      justify=tk.LEFT).pack(anchor="w", pady=2)
        ttk.Button(frame, text=_("Close"), command=win.destroy).pack(
            anchor="e", pady=(14, 0))
        win.update_idletasks()
        # Centre the dialog over the main window.
        self.root.update_idletasks()
        x = self.root.winfo_rootx() + (
            self.root.winfo_width() - win.winfo_width()) // 2
        y = self.root.winfo_rooty() + (
            self.root.winfo_height() - win.winfo_height()) // 2
        win.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    # ---------------------------------------------------------- sets cache

    def _load_sets_cache(self) -> None:
        """Worker thread: load the local cache, then refresh via one API call."""
        client = PyScryfallClient()
        had_cache = self.sets_cache.load()
        try:
            added = self.sets_cache.refresh(client)
            message = _("Set list updated: {n} sets").format(n=len(self.sets_cache))
            if added:
                message += _(" ({n} new)").format(n=added)
            self._msg_queue.put(("sets_ok", message, None))
        except ScryfallError as exc:
            if had_cache:
                self._msg_queue.put(
                    ("sets_ok",
                     _("Offline: using the set cache ({n} sets, refresh failed: {exc})")
                     .format(n=len(self.sets_cache), exc=exc), None))
            else:
                self._msg_queue.put(
                    ("sets_error", _("Could not load the set list: {exc}").format(exc=exc), None))
        finally:
            self._sets_ready.set()

    def _browse_sets(self) -> None:
        """Open a searchable browser for the sets catalogue."""
        if not self.sets_cache.sets:
            if not self._sets_ready.is_set():
                messagebox.showinfo(
                    "PyScryfall",
                    _("Set list is loading, please try again in a moment."))
            else:
                messagebox.showerror(
                    "PyScryfall",
                    _("Set list unavailable (empty cache and refresh failed)."))
            return

        win = tk.Toplevel(self.root)
        win.title(_("Browse sets"))
        win.geometry("720x480")
        win.transient(self.root)

        top = ttk.Frame(win, padding=8)
        top.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(top, text=_("Filter (name or code):")).pack(side=tk.LEFT)
        search_var = tk.StringVar()
        entry = ttk.Entry(top, textvariable=search_var, width=40)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)
        entry.focus_set()

        columns = ("code", "name", "year", "type", "cards")
        column_titles = {"code": _("Code"), "name": _("Name"), "year": _("Year"),
                         "type": _("Type"), "cards": _("Cards")}
        column_widths = {"code": 70, "name": 320, "year": 60,
                         "type": 110, "cards": 70}
        # Default sort: newest sets first.
        sort_col, sort_desc = "year", True

        tree = ttk.Treeview(win, columns=columns, show="headings", selectmode="browse")
        for col in columns:
            tree.column(col, width=column_widths[col], anchor="w")
        scroll = ttk.Scrollbar(win, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0), pady=(0, 8))
        scroll.pack(side=tk.RIGHT, fill=tk.Y, pady=(0, 8))

        def populate(*_args) -> None:
            term = search_var.get().strip()
            tree.delete(*tree.get_children())
            sets = [s for s in self.sets_cache.search(term)
                    if s.get("type") != "token"]
            if sort_col in ("year", "cards"):
                def sort_key(s):
                    value = s.get(sort_col)
                    return value if isinstance(value, int) else 0
            else:
                def sort_key(s):
                    return str(s.get(sort_col) or "").lower()
            sets.sort(key=sort_key, reverse=sort_desc)
            for s in sets:
                tree.insert("", tk.END, values=(
                    s["code"].upper(), s["name"], s.get("year") or "?",
                    s.get("type", ""), s.get("cards", 0)))

        def refresh_headings() -> None:
            for col in columns:
                arrow = ""
                if col == sort_col:
                    arrow = " \u25bc" if sort_desc else " \u25b2"
                tree.heading(col, text=column_titles[col] + arrow)

        def on_header_click(col: str) -> None:
            nonlocal sort_col, sort_desc
            if col == sort_col:
                sort_desc = not sort_desc  # toggle direction on the same column
            else:
                sort_col, sort_desc = col, False  # new column: ascending
            refresh_headings()
            populate()

        for col in columns:
            tree.heading(col, text=column_titles[col],
                         command=lambda c=col: on_header_click(c))

        def choose(event=None) -> None:
            selection = tree.selection()
            if not selection:
                return
            code = tree.item(selection[0], "values")[0]
            self.set_var.set(str(code).lower())
            win.destroy()

        search_var.trace_add("write", populate)
        tree.bind("<Double-1>", choose)
        tree.bind("<Return>", choose)
        ttk.Button(win, text=_("Select"), command=choose).pack(
            side=tk.BOTTOM, pady=(0, 8))
        refresh_headings()
        populate()

    # ------------------------------------------------------------- actions

    def _collect_params(self) -> Optional[dict]:
        set_code = self.set_var.get().strip()
        if not set_code:
            messagebox.showwarning("PyScryfall", _("Enter a set code (e.g. 'neo')."))
            return None

        colors = "".join(code for code, var in self.color_vars.items() if var.get()) or None
        rarity = self.rarity_var.get().strip() or None

        try:
            format_name = Format(self.format_var.get())
        except ValueError:
            messagebox.showerror(
                "PyScryfall",
                _("Invalid format: {value}").format(value=self.format_var.get()))
            return None

        copies = self.copies_var.get()
        if not 0 <= copies <= 4:
            messagebox.showerror("PyScryfall", _("Copies must be between 0 and 4."))
            return None

        return {
            "set_code": set_code,
            "format_name": format_name,
            "colors": colors,
            "rarity": rarity,
            "unique": self.unique_var.get(),
            "order": self.order_var.get(),
            "copies": copies,
            "output_format": self.output_format_var.get(),
            "verbose": self.verbose_var.get(),
        }

    def on_search(self) -> None:
        if self._searching:
            return
        params = self._collect_params()
        if params is None:
            return

        self._searching = True
        self.search_button.configure(state=tk.DISABLED)
        self.status_var.set(_("Searching…"))

        thread = threading.Thread(target=self._search_worker, args=(params,), daemon=True)
        thread.start()

    def _search_worker(self, params: dict) -> None:
        try:
            client = PyScryfallClient(verbose=params["verbose"])
            cards = client.search_cards(
                set_code=params["set_code"],
                format_name=params["format_name"],
                colors=params["colors"],
                rarity=params["rarity"],
                unique=params["unique"],
                order=params["order"],
            )
            self._msg_queue.put(("ok", cards, params))
        except ScryfallError as exc:
            logging.getLogger("pyscryfall.gui").error("Search failed: %s", exc)
            self._msg_queue.put(("error", str(exc), None))
        except Exception as exc:  # pragma: no cover
            logging.getLogger("pyscryfall.gui").exception("Unexpected search error")
            self._msg_queue.put(
                ("error", _("Unexpected error: {message}").format(message=exc), None))

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload, params = self._msg_queue.get_nowait()
                if kind == "debug_log":
                    # Log line for the Debug tab.
                    self._append_debug(payload)
                    continue
                if kind == "sets_ok":
                    # Sets cache refresh finished: just update the status bar.
                    self.status_var.set(payload)
                    continue
                if kind == "sets_error":
                    # The set catalogue failed to load and there is no cache.
                    # Report it in the status bar, but do NOT touch the search
                    # state: a card search may still be running in its own
                    # worker thread, and resetting here would let the user
                    # start overlapping searches that overwrite each other.
                    self.status_var.set(_("Error: {message}").format(message=payload))
                    continue
                self._searching = False
                self.search_button.configure(state=tk.NORMAL)
                if kind == "ok":
                    self._show_cards(payload, params)
                else:
                    self.status_var.set(_("Error: {message}").format(message=payload))
                    messagebox.showerror("PyScryfall", payload)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    def _append_debug(self, line: str) -> None:
        """Append a log line to the Debug tab (main thread only)."""
        at_bottom = self.debug_text.yview()[1] >= 0.999
        self.debug_text.configure(state=tk.NORMAL)
        self.debug_text.insert(tk.END, line + "\n")
        # Keep the log bounded: drop the oldest lines past ~1000.
        total = int(self.debug_text.index("end-1c").split(".")[0])
        if total > 1000:
            self.debug_text.delete("1.0", f"{total - 900}.0")
        self.debug_text.configure(state=tk.DISABLED)
        if at_bottom:
            self.debug_text.see(tk.END)

    def _clear_debug(self) -> None:
        self.debug_text.configure(state=tk.NORMAL)
        self.debug_text.delete("1.0", tk.END)
        self.debug_text.configure(state=tk.DISABLED)

    def _show_cards(self, cards: list, params: dict) -> None:
        self.cards = cards
        self.last_params = params
        self.tree.delete(*self.tree.get_children())
        for card in cards:
            usd = preferred_price(card, "usd") or "-"
            self.tree.insert(
                "", tk.END,
                values=(
                    display_name(card) or "?",
                    card.get("mana_cost") or "",
                    display_type_line(card),
                    card.get("rarity", "").capitalize(),
                    (card.get("set") or "").upper(),
                    usd,
                ),
            )
        self._update_count_label()
        self.status_var.set(
            _("Found {n} cards for set {set_code} ({format}).").format(
                n=len(cards), set_code=params["set_code"].upper(),
                format=params["format_name"].value))

    def _update_count_label(self) -> None:
        self.count_label.configure(text=_("{} cards").format(len(self.cards)))

    def on_clear(self) -> None:
        self.cards = []
        self.tree.delete(*self.tree.get_children())
        self._update_count_label()
        self.status_var.set(_("Results cleared."))

    def _retranslate(self) -> None:
        """Re-render every translatable piece of text in the new language."""
        for update in self._i18n_updaters:
            update()
        self.root.title(_("PyScryfall — search cards from Scryfall"))
        for col, key in zip(COLUMNS, COLUMN_TITLE_KEYS):
            self.tree.heading(col, text=_(key))
        self._update_count_label()
        self.status_var.set(_("Ready."))

    def _on_language_change(self, event=None) -> None:
        """Language picker changed: activate and persist the new language."""
        endonym = self.language_var.get()
        code = next((c for c, name in LANGUAGE_LABELS.items() if name == endonym), None)
        if not code or code == get_language():
            return
        set_language(code)
        save_language(code)
        self._retranslate()

    def build_output(self) -> str:
        """Build the decklist / output content from current results."""
        import json

        params = getattr(self, "last_params", None)
        copies = params["copies"] if params else 0
        if params and params.get("output_format") == "json":
            return json.dumps(self.cards, indent=2)

        lines = []
        for card in self.cards:
            name = display_name(card) or "Unknown"
            set_name = (card.get("set") or "").upper()
            if copies > 0:
                lines.append(f"{copies} {name} ({set_name})")
            else:
                lines.append(f"{name} ({set_name})")
        return "\n".join(lines)

    def on_save(self) -> None:
        if not self.cards:
            messagebox.showinfo("PyScryfall", _("No results to save."))
            return
        params = getattr(self, "last_params", None)
        ext = "json" if params and params.get("output_format") == "json" else "txt"
        path = filedialog.asksaveasfilename(
            defaultextension=f".{ext}",
            filetypes=[(_("Text"), "*.txt"), ("JSON", "*.json")],
            title=_("Save results"),
        )
        if not path:
            return
        try:
            out = Path(path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(self.build_output(), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("PyScryfall",
                                 _("Could not save the file: {exc}").format(exc=exc))
            return
        self.status_var.set(_("Saved to {path}").format(path=path))
        messagebox.showinfo("PyScryfall",
                            _("Results saved to:\n{path}").format(path=path))

    def on_copy(self) -> None:
        if not self.cards:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.build_output())
        self.status_var.set(_("Results copied to clipboard."))


def launch_gui(language: Optional[str] = None) -> None:
    """Open the PyScryfall graphical interface."""
    set_language(resolve_language(language))
    if tk is None:
        raise RuntimeError(_("tkinter not available: "
                             "reinstall Python with the tcl/tk option."))
    logging.getLogger("pyscryfall.client").setLevel(logging.INFO)
    root = tk.Tk()
    try:
        style = ttk.Style(root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
    except tk.TclError:
        pass
    PyScryfallGUI(root)
    root.mainloop()


if __name__ == "__main__":
    launch_gui()