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

from .client import PyScryfallClient, ScryfallError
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
COLUMN_TITLES = ("Nome", "Costo", "Tipo", "Rarità", "Set", "Prezzo $")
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
        self.root.title("PyScryfall — cerca carte da Scryfall")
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

        # Sets catalogue: loaded from the local JSON cache and refreshed
        # with a single API call in the background at every startup.
        self.sets_cache = SetsCache()
        self._sets_ready = threading.Event()
        threading.Thread(target=self._load_sets_cache, daemon=True).start()

        self._build_statusbar()
        self._build_filters()
        self._build_results()

        # Capture pyscryfall activity into the Debug tab: INFO-level lines
        # always, DEBUG details when "Modalità verbose" is enabled.
        py_logger = logging.getLogger("pyscryfall")
        py_logger.addHandler(_DebugLogHandler(self._msg_queue))
        py_logger.setLevel(logging.DEBUG)

        self.root.after(100, self._poll_queue)

    # ------------------------------------------------------------------ UI

    def _build_filters(self) -> None:
        frame = ttk.LabelFrame(self.root, text="Filtri di ricerca", padding=10)
        frame.pack(side=tk.LEFT, fill=tk.Y, padx=(10, 5), pady=10)

        row = 0
        self.set_var = tk.StringVar()
        ttk.Label(frame, text="Set (es. neo):").grid(row=row, column=0, sticky="w")
        set_entry_frame = ttk.Frame(frame)
        set_entry_frame.grid(row=row, column=1, sticky="ew", pady=2)
        ttk.Entry(set_entry_frame, textvariable=self.set_var, width=10).pack(
            side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(set_entry_frame, text="Sfoglia…", width=8,
                   command=self._browse_sets).pack(side=tk.LEFT, padx=(4, 0))
        row += 1

        self.format_var = tk.StringVar(value=Format.PAUPER.value)
        ttk.Label(frame, text="Formato:").grid(row=row, column=0, sticky="w")
        ttk.Combobox(
            frame, textvariable=self.format_var, width=14, state="readonly",
            values=[f.value for f in Format],
        ).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        self.rarity_var = tk.StringVar(value="")
        rarity_values = [""] + [r.value for r in Rarity]
        ttk.Label(frame, text="Rarità (vuoto = tutte):").grid(row=row, column=0, sticky="w")
        ttk.Combobox(
            frame, textvariable=self.rarity_var, width=14, state="readonly",
            values=rarity_values,
        ).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        ttk.Label(frame, text="Colori (vuoto = tutti):").grid(row=row, column=0, sticky="w")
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
        ttk.Label(frame, text="Copie per carta (0–4):").grid(row=row, column=0, sticky="w")
        ttk.Spinbox(frame, from_=0, to=4, textvariable=self.copies_var, width=4).grid(
            row=row, column=1, sticky="w", pady=2)
        row += 1

        self.unique_var = tk.StringVar(value="prints")
        ttk.Label(frame, text="Unicità:").grid(row=row, column=0, sticky="w")
        ttk.Combobox(
            frame, textvariable=self.unique_var, width=14, state="readonly",
            values=UNIQUE_OPTIONS,
        ).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        self.order_var = tk.StringVar(value="name")
        ttk.Label(frame, text="Ordina per:").grid(row=row, column=0, sticky="w")
        ttk.Combobox(
            frame, textvariable=self.order_var, width=14, state="readonly",
            values=ORDER_OPTIONS,
        ).grid(row=row, column=1, sticky="ew", pady=2)
        row += 1

        self.output_format_var = tk.StringVar(value="txt")
        ttk.Label(frame, text="Formato output:").grid(row=row, column=0, sticky="w")
        of_frame = ttk.Frame(frame)
        of_frame.grid(row=row, column=1, sticky="w", pady=2)
        ttk.Radiobutton(of_frame, text="Testo (.txt)", variable=self.output_format_var,
                        value="txt").grid(row=0, column=0)
        ttk.Radiobutton(of_frame, text="JSON", variable=self.output_format_var,
                        value="json").grid(row=0, column=1, padx=6)
        row += 1

        ttk.Separator(frame).grid(row=row, column=0, columnspan=2, sticky="ew", pady=6)
        row += 1

        self.verbose_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(frame, text="Modalità verbose", variable=self.verbose_var).grid(
            row=row, column=0, columnspan=2, sticky="w")
        row += 1

        self.search_button = ttk.Button(frame, text="Cerca", command=self.on_search)
        self.search_button.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        row += 1

        self.clear_button = ttk.Button(frame, text="Pulizza risultati", command=self.on_clear)
        self.clear_button.grid(row=row, column=0, columnspan=2, sticky="ew", pady=4)

        frame.columnconfigure(1, weight=1)

    def _build_results(self) -> None:
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                           padx=(5, 10), pady=10)

        # --- Tab 1: card results -------------------------------------
        results_tab = ttk.Frame(self.notebook)
        self.notebook.add(results_tab, text="Risultati")

        toolbar = ttk.Frame(results_tab)
        toolbar.pack(side=tk.TOP, fill=tk.X, pady=(0, 5))
        self.save_button = ttk.Button(toolbar, text="Salva su file…", command=self.on_save)
        self.save_button.pack(side=tk.LEFT)
        self.copy_button = ttk.Button(toolbar, text="Copia negli appunti", command=self.on_copy)
        self.copy_button.pack(side=tk.LEFT, padx=6)
        self.count_label = ttk.Label(toolbar, text="0 carte")
        self.count_label.pack(side=tk.RIGHT)

        table_frame = ttk.Frame(results_tab)
        table_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(table_frame, columns=COLUMNS, show="headings")
        for col, title, width in zip(COLUMNS, COLUMN_TITLES, COLUMN_WIDTHS):
            self.tree.heading(col, text=title)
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
        self.notebook.add(debug_tab, text="Debug")

        debug_toolbar = ttk.Frame(debug_tab)
        debug_toolbar.pack(side=tk.TOP, fill=tk.X, pady=(0, 5))
        ttk.Label(
            debug_toolbar,
            text="Log di attività — info sempre visibili, dettagli con «Modalità verbose»:",
        ).pack(side=tk.LEFT)
        ttk.Button(debug_toolbar, text="Pulisci", command=self._clear_debug).pack(
            side=tk.RIGHT)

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

        self._append_debug("Log di debug avviato.")

    def _build_statusbar(self) -> None:
        self.status_var = tk.StringVar(value="Pronto.")
        self.status_bar = ttk.Label(self.root, textvariable=self.status_var, anchor="w",
                                    relief=tk.SUNKEN, padding=(6, 3))
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    # ---------------------------------------------------------- sets cache

    def _load_sets_cache(self) -> None:
        """Worker thread: load the local cache, then refresh via one API call."""
        client = PyScryfallClient()
        had_cache = self.sets_cache.load()
        try:
            added = self.sets_cache.refresh(client)
            message = f"Lista set aggiornata: {len(self.sets_cache)} set"
            if added:
                message += f" ({added} nuovi)"
            self._msg_queue.put(("sets_ok", message, None))
        except ScryfallError as exc:
            if had_cache:
                self._msg_queue.put(
                    ("sets_ok",
                     f"Offline: uso la cache dei set ({len(self.sets_cache)} set, "
                     f"refresh fallito: {exc})", None))
            else:
                self._msg_queue.put(
                    ("error", f"Impossibile caricare la lista dei set: {exc}", None))
        finally:
            self._sets_ready.set()

    def _browse_sets(self) -> None:
        """Open a searchable browser for the sets catalogue."""
        if not self.sets_cache.sets:
            if not self._sets_ready.is_set():
                messagebox.showinfo("PyScryfall",
                                    "Lista set in caricamento, riprova tra un momento.")
            else:
                messagebox.showerror(
                    "PyScryfall",
                    "Lista set non disponibile (cache vuota e aggiornamento fallito).")
            return

        win = tk.Toplevel(self.root)
        win.title("Sfoglia set")
        win.geometry("720x480")
        win.transient(self.root)

        top = ttk.Frame(win, padding=8)
        top.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(top, text="Filtra (nome o codice):").pack(side=tk.LEFT)
        search_var = tk.StringVar()
        entry = ttk.Entry(top, textvariable=search_var, width=40)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)
        entry.focus_set()

        columns = ("code", "name", "year", "type", "cards")
        column_titles = {"code": "Code", "name": "Nome", "year": "Anno",
                         "type": "Tipo", "cards": "Carte"}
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
        ttk.Button(win, text="Seleziona", command=choose).pack(
            side=tk.BOTTOM, pady=(0, 8))
        refresh_headings()
        populate()

    # ------------------------------------------------------------- actions

    def _collect_params(self) -> Optional[dict]:
        set_code = self.set_var.get().strip()
        if not set_code:
            messagebox.showwarning("PyScryfall", "Inserisci un codice set (es. 'neo').")
            return None

        colors = "".join(code for code, var in self.color_vars.items() if var.get()) or None
        rarity = self.rarity_var.get().strip() or None

        try:
            format_name = Format(self.format_var.get())
        except ValueError:
            messagebox.showerror("PyScryfall", f"Formato non valido: {self.format_var.get()}")
            return None

        copies = self.copies_var.get()
        if not 0 <= copies <= 4:
            messagebox.showerror("PyScryfall", "Le copie devono essere comprese tra 0 e 4.")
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
        self.status_var.set("Ricerca in corso…")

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
            self._msg_queue.put(("error", f"Errore imprevisto: {exc}", None))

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
                self._searching = False
                self.search_button.configure(state=tk.NORMAL)
                if kind == "ok":
                    self._show_cards(payload, params)
                else:
                    self.status_var.set(f"Errore: {payload}")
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
            prices = card.get("prices") or {}
            usd = prices.get("usd") or prices.get("usd_foil") or "-"
            self.tree.insert(
                "", tk.END,
                values=(
                    card.get("name", "?"),
                    card.get("mana_cost") or "",
                    card.get("type_line") or "",
                    card.get("rarity", "").capitalize(),
                    (card.get("set") or "").upper(),
                    usd,
                ),
            )
        self.count_label.configure(text=f"{len(cards)} carte")
        self.status_var.set(f"Trovate {len(cards)} carte per il set "
                            f"{params['set_code'].upper()} ({params['format_name'].value}).")

    def on_clear(self) -> None:
        self.cards = []
        self.tree.delete(*self.tree.get_children())
        self.count_label.configure(text="0 carte")
        self.status_var.set("Risultati puliti.")

    def build_output(self) -> str:
        """Build the decklist / output content from current results."""
        import json

        params = getattr(self, "last_params", None)
        copies = params["copies"] if params else 0
        if params and params.get("output_format") == "json":
            return json.dumps(self.cards, indent=2)

        lines = []
        for card in self.cards:
            name = card.get("name", "Unknown")
            set_name = (card.get("set") or "").upper()
            if copies > 0:
                lines.append(f"{copies} {name} ({set_name})")
            else:
                lines.append(f"{name} ({set_name})")
        return "\n".join(lines)

    def on_save(self) -> None:
        if not self.cards:
            messagebox.showinfo("PyScryfall", "Nessun risultato da salvare.")
            return
        params = getattr(self, "last_params", None)
        ext = "json" if params and params.get("output_format") == "json" else "txt"
        path = filedialog.asksaveasfilename(
            defaultextension=f".{ext}",
            filetypes=[("Testo", "*.txt"), ("JSON", "*.json")],
            title="Salva risultati",
        )
        if not path:
            return
        try:
            out = Path(path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(self.build_output(), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("PyScryfall", f"Impossibile salvare il file: {exc}")
            return
        self.status_var.set(f"Salvato in {path}")
        messagebox.showinfo("PyScryfall", f"Risultati salvati in:\n{path}")

    def on_copy(self) -> None:
        if not self.cards:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.build_output())
        self.status_var.set("Risultati copiati negli appunti.")


def launch_gui() -> None:
    """Open the PyScryfall graphical interface."""
    if tk is None:
        raise RuntimeError("tkinter non disponibile: reinstalla Python con l'opzione tcl/tk.")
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