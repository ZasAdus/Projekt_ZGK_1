"""Desktop GUI for generating charts from TSV files."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from PIL import Image, ImageTk

from chart_generator import parse_tsv_text, render_chart, save_chart, sort_data

_EDITOR_SEPARATOR = " → "
_SORT_OPTIONS = {
    "Brak sortowania": "none",
    "Nazwa A–Z": "name_asc",
    "Nazwa Z–A": "name_desc",
    "Wartość rosnąco": "value_asc",
    "Wartość malejąco": "value_desc",
}


class ChartApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Wykresy z pliku TSV")
        self.root.geometry("1100x780")
        self.root.minsize(820, 620)
        self._configure_styles()

        self.file_path = tk.StringVar()
        self.chart_type = tk.StringVar(value="Słupkowy")
        self.sort_order = tk.StringVar(value="Brak sortowania")
        self.status = tk.StringVar(value="Wybierz plik TSV z dwiema kolumnami: nazwa i wartość.")
        self.data: list[tuple[str, float]] = []
        self.chart_image = None
        self.preview_image = None

        header = ttk.Frame(root, padding=(24, 20, 24, 12))
        header.pack(fill=tk.X)
        ttk.Label(header, text="Wykresy z TSV", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(
            header,
            text="Wczytaj dane, dopasuj widok i wygeneruj wykres.",
            style="Muted.TLabel",
        ).pack(anchor=tk.W, pady=(3, 0))

        controls = ttk.Frame(root, padding=16, style="Card.TFrame")
        controls.pack(fill=tk.X, padx=24)
        ttk.Label(controls, text="Plik TSV", style="Card.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 10)
        )
        ttk.Entry(controls, textvariable=self.file_path).grid(row=0, column=1, sticky="ew")
        ttk.Button(controls, text="Wybierz plik…", command=self.choose_file).grid(
            row=0, column=2, padx=(8, 0)
        )

        ttk.Label(controls, text="Typ wykresu", style="Card.TLabel").grid(
            row=1, column=0, sticky="w", pady=(12, 0), padx=(0, 10)
        )
        chart_picker = ttk.Combobox(
            controls,
            textvariable=self.chart_type,
            values=("Słupkowy", "Kołowy"),
            state="readonly",
            width=14,
        )
        chart_picker.grid(row=1, column=1, sticky="w", pady=(12, 0))
        chart_picker.bind("<<ComboboxSelected>>", self._options_changed)

        buttons = ttk.Frame(controls)
        buttons.grid(row=2, column=0, columnspan=3, sticky="w", pady=(14, 0))
        ttk.Button(
            buttons,
            text="Generuj wykres",
            command=self.generate_chart,
            style="Primary.TButton",
        ).pack(side=tk.LEFT)
        self.save_button = ttk.Button(
            buttons, text="Zapisz jako PNG…", command=self.save_image, state=tk.DISABLED
        )
        controls.columnconfigure(1, weight=1)

        status_panel = ttk.Frame(root, padding=(12, 8), style="Card.TFrame")
        status_panel.pack(fill=tk.X, padx=24, pady=(12, 12))
        ttk.Label(status_panel, textvariable=self.status, style="CardMuted.TLabel").pack(
            anchor=tk.W
        )

        content = ttk.Frame(root)
        content.pack(fill=tk.BOTH, expand=True, padx=24, pady=(0, 20))
        content.columnconfigure(0, weight=4, minsize=400)
        content.columnconfigure(1, weight=1, minsize=260)
        content.rowconfigure(0, weight=1)

        chart_panel = ttk.Frame(content, padding=16, style="Card.TFrame")
        chart_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        sort_controls = ttk.Frame(chart_panel, style="Card.TFrame")
        sort_controls.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))
        ttk.Label(sort_controls, text="Sortuj wykres", style="CardMuted.TLabel").pack(
            side=tk.LEFT, padx=(0, 10)
        )
        sort_picker = ttk.Combobox(
            sort_controls,
            textvariable=self.sort_order,
            values=tuple(_SORT_OPTIONS),
            state="readonly",
            width=18,
        )
        sort_picker.pack(side=tk.LEFT)
        sort_picker.bind("<<ComboboxSelected>>", self._options_changed)

        self.preview = ttk.Label(
            chart_panel,
            text="Podgląd wykresu pojawi się tutaj.",
            anchor=tk.CENTER,
            style="CardMuted.TLabel",
        )
        self.preview.pack(fill=tk.BOTH, expand=True)
        self.preview.bind("<Configure>", self._resize_preview)

        editor_panel = ttk.Frame(content, padding=16, style="Card.TFrame")
        editor_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        ttk.Label(editor_panel, text="Edytor danych", style="Section.TLabel").pack(
            anchor=tk.W
        )
        ttk.Label(
            editor_panel,
            text="TSV · → oznacza separator kolumn",
            style="CardMuted.TLabel",
        ).pack(
            anchor=tk.W, pady=(3, 10)
        )
        self.editor = ScrolledText(
            editor_panel,
            wrap=tk.NONE,
            undo=True,
            width=32,
            font=("Consolas", 10),
            background="#0d1420",
            foreground="#dce6f2",
            insertbackground="#f2f6fc",
            selectbackground="#315b8e",
            selectforeground="#ffffff",
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=1,
            highlightbackground="#2a3648",
            highlightcolor="#69a7ff",
            padx=10,
            pady=10,
        )
        self.editor.pack(fill=tk.BOTH, expand=True)
        self.editor.vbar.configure(
            background="#273449",
            activebackground="#40536d",
            troughcolor="#0d1420",
            bd=0,
            highlightthickness=0,
            relief=tk.FLAT,
        )
        self.editor.bind("<Tab>", self._insert_tab)
        self.save_file_button = ttk.Button(
            editor_panel,
            text="Zapisz zmiany",
            command=self.save_file,
            state=tk.DISABLED,
        )
        self.save_file_button.pack(anchor=tk.W, pady=(8, 0))

    def _configure_styles(self) -> None:
        colors = {
            "background": "#10151f",
            "surface": "#171f2d",
            "surface_hover": "#243247",
            "text": "#e5edf7",
            "muted": "#9aa9bd",
            "accent": "#8bbcff",
            "accent_hover": "#a5cbff",
            "border": "#2a3648",
        }
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        self.root.configure(background=colors["background"])
        style.configure("TFrame", background=colors["background"])
        style.configure("Card.TFrame", background=colors["surface"])
        style.configure(
            "TLabel",
            background=colors["background"],
            foreground=colors["text"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "Card.TLabel",
            background=colors["surface"],
            foreground=colors["text"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "CardMuted.TLabel",
            background=colors["surface"],
            foreground=colors["muted"],
            font=("Segoe UI", 9),
        )
        style.configure(
            "Muted.TLabel",
            background=colors["background"],
            foreground=colors["muted"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "Title.TLabel",
            background=colors["background"],
            foreground=colors["text"],
            font=("Segoe UI", 22, "bold"),
        )
        style.configure(
            "Section.TLabel",
            background=colors["surface"],
            foreground=colors["text"],
            font=("Segoe UI", 12, "bold"),
        )
        style.configure(
            "TButton",
            background=colors["surface_hover"],
            foreground=colors["text"],
            borderwidth=0,
            padding=(12, 8),
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "TButton",
            background=[
                ("disabled", colors["surface"]),
                ("active", "#30415a"),
            ],
            foreground=[("disabled", "#64748b"), ("active", colors["text"])],
        )
        style.configure(
            "Primary.TButton",
            background=colors["accent"],
            foreground="#10151f",
        )
        style.map(
            "Primary.TButton",
            background=[
                ("disabled", "#39485d"),
                ("active", colors["accent_hover"]),
            ],
            foreground=[("disabled", "#8996a8"), ("active", "#10151f")],
        )
        style.configure(
            "TEntry",
            fieldbackground="#0d1420",
            foreground=colors["text"],
            bordercolor=colors["border"],
            lightcolor=colors["border"],
            darkcolor=colors["border"],
            padding=8,
        )
        style.configure(
            "TCombobox",
            fieldbackground="#0d1420",
            background=colors["surface_hover"],
            foreground=colors["text"],
            arrowcolor=colors["muted"],
            bordercolor=colors["border"],
            lightcolor=colors["border"],
            darkcolor=colors["border"],
            padding=6,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", "#0d1420")],
            foreground=[("readonly", colors["text"])],
            selectbackground=[("readonly", "#0d1420")],
            selectforeground=[("readonly", colors["text"])],
        )
        style.configure("TPanedwindow", background=colors["background"])
        self.root.option_add("*TCombobox*Listbox.background", "#0d1420")
        self.root.option_add("*TCombobox*Listbox.foreground", colors["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#315b8e")
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

    def _insert_tab(self, _event: tk.Event) -> str:
        self.editor.insert(tk.INSERT, _EDITOR_SEPARATOR)
        return "break"

    def _editor_tsv(self) -> str:
        return self.editor.get("1.0", "end-1c").replace(_EDITOR_SEPARATOR, "\t")

    def choose_file(self) -> None:
        selected = filedialog.askopenfilename(
            title="Wybierz plik TSV",
            filetypes=(("Pliki TSV", "*.tsv"), ("Wszystkie pliki", "*.*")),
        )
        if not selected:
            return
        self.file_path.set(selected)
        try:
            with open(selected, "r", encoding="utf-8-sig", newline="") as file:
                contents = file.read()
        except (OSError, UnicodeDecodeError) as error:
            self.data = []
            self.status.set("Nie udało się wczytać pliku.")
            messagebox.showerror("Błąd wczytywania pliku", str(error), parent=self.root)
            return
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", contents.replace("\t", _EDITOR_SEPARATOR))
        self.save_file_button.configure(state=tk.NORMAL)
        try:
            self.data = parse_tsv_text(contents)
        except ValueError:
            self.data = []
            self.status.set("Plik wczytano do edytora; sprawdź format danych TSV.")
            return
        self.status.set(f"Wczytano {len(self.data)} wierszy danych.")

    def _options_changed(self, _event: tk.Event) -> None:
        if self.data:
            self.generate_chart()

    def generate_chart(self) -> None:
        path = self.file_path.get().strip()
        if not path:
            messagebox.showinfo("Brak pliku", "Najpierw wybierz plik TSV.", parent=self.root)
            return
        try:
            self.data = parse_tsv_text(self._editor_tsv())
            chart_key = "pie" if self.chart_type.get() == "Kołowy" else "bar"
            chart_data = sort_data(self.data, _SORT_OPTIONS[self.sort_order.get()])
            self.chart_image = render_chart(chart_data, chart_key, Path(path).stem)
        except (OSError, ValueError) as error:
            self.chart_image = None
            self.save_button.configure(state=tk.DISABLED)
            self.save_button.pack_forget()
            self.preview_image = None
            self.preview.configure(image="", text="Podgląd wykresu pojawi się tutaj.")
            self.status.set("Nie udało się wygenerować wykresu.")
            messagebox.showerror("Błąd generowania wykresu", str(error), parent=self.root)
            return

        self.save_button.configure(state=tk.NORMAL)
        if not self.save_button.winfo_manager():
            self.save_button.pack(side=tk.LEFT, padx=(8, 0))
        self.status.set(f"Wykres gotowy — liczba kategorii: {len(self.data)}.")
        self._resize_preview()

    def save_file(self) -> None:
        path = self.file_path.get().strip()
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="") as file:
                file.write(self._editor_tsv())
        except OSError as error:
            messagebox.showerror("Błąd zapisu pliku", str(error), parent=self.root)
            return
        self.status.set(f"Zapisano plik: {path}")

    def _resize_preview(self, _event: tk.Event | None = None) -> None:
        if self.chart_image is None:
            return
        available_width = max(1, self.preview.winfo_width() - 24)
        available_height = max(1, self.preview.winfo_height() - 24)
        image = Image.fromarray(self.chart_image)
        image.thumbnail((available_width, available_height), Image.Resampling.LANCZOS)
        self.preview_image = ImageTk.PhotoImage(image)
        self.preview.configure(image=self.preview_image, text="")

    def save_image(self) -> None:
        if self.chart_image is None:
            return
        chart_name = "kolowy" if self.chart_type.get() == "Kołowy" else "slupkowy"
        default_name = f"{Path(self.file_path.get()).stem}_{chart_name}.png"
        destination = filedialog.asksaveasfilename(
            title="Zapisz wykres",
            defaultextension=".png",
            initialfile=default_name,
            filetypes=(("Obraz PNG", "*.png"),),
        )
        if not destination:
            return
        try:
            save_chart(self.chart_image, destination)
        except OSError as error:
            messagebox.showerror("Błąd zapisu", str(error), parent=self.root)
            return
        self.status.set(f"Zapisano wykres: {destination}")


def main() -> None:
    root = tk.Tk()
    ChartApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()