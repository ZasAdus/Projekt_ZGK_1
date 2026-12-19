"""Desktop GUI for generating charts from TSV files."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from PIL import Image, ImageTk

from chart_generator import parse_tsv_text, render_chart, save_chart, sort_data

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
        self.data: list[tuple[str, float]] = []
        self.chart_image = None
        self.preview_image = None

        header = ttk.Frame(root, padding=(28, 22, 28, 16))
        header.pack(fill=tk.X)
        ttk.Label(header, text="Wykresy z TSV", style="Title.TLabel").pack(
            anchor=tk.W, pady=(4, 0)
        )
        ttk.Label(
            header,
            text="Wczytaj dane, dopasuj widok i nadaj im nową formę.",
            style="Muted.TLabel",
        ).pack(anchor=tk.W, pady=(2, 0))

        controls = ttk.Frame(root, padding=(18, 14), style="Card.TFrame")
        controls.pack(fill=tk.X, padx=28, pady=(0, 30))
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

        buttons = ttk.Frame(controls, style="Card.TFrame")
        buttons.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(14, 0))
        action_group = ttk.Frame(buttons, style="Card.TFrame")
        action_group.pack(anchor=tk.CENTER)
        ttk.Button(
            action_group,
            text="Generuj wykres",
            command=self.generate_chart,
            style="Primary.TButton",
        ).pack(side=tk.LEFT)
        self.save_button = ttk.Button(
            action_group,
            text="Zapisz jako PNG…",
            command=self.save_image,
            state=tk.DISABLED,
        )
        controls.columnconfigure(1, weight=1)


        content = ttk.Frame(root)
        content.pack(fill=tk.BOTH, expand=True, padx=28, pady=(0, 24))
        content.columnconfigure(0, weight=3, minsize=380)
        content.columnconfigure(1, weight=2, minsize=280)
        content.rowconfigure(0, weight=1)

        chart_panel = ttk.Frame(content, padding=(18, 16), style="Card.TFrame")
        chart_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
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
        sort_picker.bind("<<ComboboxSelected>>", self._sort_changed)

        self.preview = ttk.Label(
            chart_panel,
            text="Podgląd wykresu pojawi się tutaj.",
            anchor=tk.CENTER,
            style="CardMuted.TLabel",
        )
        self.preview.pack(fill=tk.BOTH, expand=True)
        self.preview.bind("<Configure>", self._resize_preview)

        editor_panel = ttk.Frame(content, padding=(18, 16), style="Card.TFrame")
        editor_panel.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        ttk.Label(editor_panel, text="Edytor danych", style="Section.TLabel").pack(
            anchor=tk.W, pady=(5, 0)
        )
        self.editor = ScrolledText(
            editor_panel,
            wrap=tk.NONE,
            undo=True,
            width=32,
            font=("Consolas", 10),
            background="#f5f1e8",
            foreground="#293b34",
            insertbackground="#b95f42",
            selectbackground="#d9e5d9",
            selectforeground="#293b34",
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=1,
            highlightbackground="#ded8cb",
            highlightcolor="#b95f42",
            padx=10,
            pady=10,
        )
        self.editor.pack(fill=tk.BOTH, expand=True)
        self.editor.vbar.configure(
            background="#d6d0c4",
            activebackground="#a6b5a7",
            troughcolor="#f5f1e8",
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
            "background": "#eee9df",
            "surface": "#fffdf8",
            "surface_hover": "#e5e9df",
            "text": "#293b34",
            "muted": "#78847a",
            "accent": "#315c49",
            "accent_hover": "#42725b",
            "border": "#ded8cb",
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
            "Eyebrow.TLabel",
            background=colors["background"],
            foreground="#b95f42",
            font=("Segoe UI", 8, "bold"),
        )
        style.configure(
            "Eyebrow.Card.TLabel",
            background=colors["surface"],
            foreground="#b95f42",
            font=("Segoe UI", 8, "bold"),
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
                ("active", "#d9e1d7"),
            ],
            foreground=[("disabled", "#a4aaa2"), ("active", colors["text"])],
        )
        style.configure(
            "Primary.TButton",
            background=colors["accent"],
            foreground="#fffdf8",
        )
        style.map(
            "Primary.TButton",
            background=[
                ("disabled", "#aeb9af"),
                ("active", colors["accent_hover"]),
            ],
            foreground=[("disabled", "#e7ebe5"), ("active", "#fffdf8")],
        )
        style.configure(
            "TEntry",
            fieldbackground="#f5f1e8",
            foreground=colors["text"],
            bordercolor=colors["border"],
            lightcolor=colors["border"],
            darkcolor=colors["border"],
            padding=8,
        )
        style.configure(
            "TCombobox",
            fieldbackground="#f5f1e8",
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
            fieldbackground=[("readonly", "#f5f1e8")],
            foreground=[("readonly", colors["text"])],
            selectbackground=[("readonly", "#f5f1e8")],
            selectforeground=[("readonly", colors["text"])],
        )
        style.configure("TPanedwindow", background=colors["background"])
        self.root.option_add("*TCombobox*Listbox.background", "#f5f1e8")
        self.root.option_add("*TCombobox*Listbox.foreground", colors["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#d9e5d9")
        self.root.option_add("*TCombobox*Listbox.selectForeground", colors["text"])

    def _insert_tab(self, _event: tk.Event) -> str:
        self.editor.insert(tk.INSERT, "\t")
        return "break"

    def _editor_tsv(self) -> str:
        return self.editor.get("1.0", "end-1c")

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
            messagebox.showerror("Błąd wczytywania pliku", str(error), parent=self.root)
            return
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", contents)
        self.save_file_button.configure(state=tk.NORMAL)
        try:
            self.data = parse_tsv_text(contents)
        except ValueError:
            self.data = []
            return

    def _sort_changed(self, _event: tk.Event) -> None:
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
            messagebox.showerror("Błąd generowania wykresu", str(error), parent=self.root)
            return

        self.save_button.configure(state=tk.NORMAL)
        if not self.save_button.winfo_manager():
            self.save_button.pack(side=tk.LEFT, padx=(8, 0))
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


def main() -> None:
    root = tk.Tk()
    ChartApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()