"""TSV parsing and matplotlib-backed chart rendering."""

from __future__ import annotations

import csv
import io
import math
import os
import textwrap

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from PIL import Image


_LABEL_HEADERS = {"label", "name", "category", "nazwa", "kategoria"}
_VALUE_HEADERS = {"value", "amount", "number", "wartość", "wartosc", "liczba"}
_BG = "#F9FAFC"
_COLORS = [
    "#3A7CC0", "#E78E40", "#53A371", "#CB5B5D", "#8F6FBE", "#4CA9B2",
    "#D3B145", "#C074A1", "#7E9153", "#77859D", "#E0703F", "#5495D2",
]


def parse_tsv(path: str | os.PathLike[str]) -> list[tuple[str, float]]:
    """Read category/value pairs from a UTF-8 TSV file."""
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as file:
            text = file.read()
    except UnicodeDecodeError as error:
        raise ValueError("Plik musi być zapisany w kodowaniu UTF-8.") from error
    return parse_tsv_text(text)


def parse_tsv_text(text: str) -> list[tuple[str, float]]:
    """Read category/value pairs from TSV text."""
    data: list[tuple[str, float]] = []

    rows = csv.reader(io.StringIO(text), delimiter="\t")
    for line_number, row in enumerate(rows, start=1):
        if not row or all(not cell.strip() for cell in row):
            continue
        if line_number == 1 and len(row) == 2:
            first, second = (cell.strip().casefold() for cell in row)
            if first in _LABEL_HEADERS and second in _VALUE_HEADERS:
                continue
        if len(row) != 2:
            raise ValueError(
                f"Wiersz {line_number}: oczekiwano dwóch kolumn "
                "(nazwa kategorii i wartość)."
            )

        label, raw_value = (cell.strip() for cell in row)
        if not label:
            raise ValueError(f"Wiersz {line_number}: nazwa kategorii jest pusta.")
        if not raw_value:
            raise ValueError(f"Wiersz {line_number}: wartość jest pusta.")

        normalized_value = raw_value.replace(",", ".") if "," in raw_value and "." not in raw_value else raw_value
        try:
            value = float(normalized_value)
        except ValueError as error:
            raise ValueError(
                f"Wiersz {line_number}: „{raw_value}” nie jest poprawną liczbą."
            ) from error
        if not math.isfinite(value):
            raise ValueError(f"Wiersz {line_number}: wartość musi być skończoną liczbą.")
        data.append((label, value))

    if not data:
        raise ValueError("Plik nie zawiera żadnych danych do wyświetlenia.")
    return data


def sort_data(
    data: list[tuple[str, float]], sort_order: str
) -> list[tuple[str, float]]:
    """Return category/value pairs sorted according to the selected order."""
    if sort_order == "none":
        return list(data)
    reverse = sort_order.endswith("_desc")
    if sort_order in ("name_asc", "name_desc"):
        return sorted(data, key=lambda item: item[0].casefold(), reverse=reverse)
    if sort_order in ("value_asc", "value_desc"):
        return sorted(data, key=lambda item: item[1], reverse=reverse)
    raise ValueError(f"Nieobsługiwany sposób sortowania: {sort_order}")


def _to_array(fig: Figure) -> np.ndarray:
    """Render a figure to an RGB numpy array."""
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    return np.asarray(canvas.buffer_rgba())[:, :, :3].copy()


def _style_legend(legend) -> None:
    """Make the legend heading bold and slightly larger."""
    legend.get_title().set_fontweight("bold")
    legend.get_title().set_fontsize(13)


def _render_pie(data: list[tuple[str, float]], title: str) -> np.ndarray:
    if any(value < 0 for _, value in data):
        raise ValueError("Wykres kołowy nie obsługuje wartości ujemnych.")
    total = sum(value for _, value in data)
    if total <= 0:
        raise ValueError("Suma wartości na wykresie kołowym musi być większa od zera.")

    values = [value for _, value in data]
    legend = [
        textwrap.fill(f"{label} — {value:g} ({value / total:.1%})", 40)
        for label, value in data
    ]
    colors = [_COLORS[i % len(_COLORS)] for i in range(len(data))]

    fig = Figure(figsize=(10, max(6.8, 0.45 * len(data) + 2)), dpi=100, facecolor=_BG)
    ax = fig.add_subplot(facecolor=_BG)
    wedges, _ = ax.pie(
        values,
        colors=colors,
        startangle=90,
        counterclock=False,
        wedgeprops={"edgecolor": _BG},
    )
    _style_legend(
        ax.legend(
            wedges,
            legend,
            title="Legenda",
            loc="center left",
            bbox_to_anchor=(1.0, 0.5),
            frameon=False,
            alignment="left",
        )
    )
    ax.set_title(title, fontsize=18)
    fig.subplots_adjust(left=0.03, right=0.58, top=0.9, bottom=0.05)
    return _to_array(fig)


def _render_bar(data: list[tuple[str, float]], title: str) -> np.ndarray:
    labels = [textwrap.fill(label, 12) for label, _ in data]
    values = [value for _, value in data]
    colors = [_COLORS[i % len(_COLORS)] for i in range(len(data))]

    fig = Figure(
        figsize=(max(12, min(32, 4.5 + len(data))), 7.6), dpi=100, facecolor=_BG
    )
    ax = fig.add_subplot(facecolor=_BG)
    bars = ax.bar(range(len(data)), values, color=colors, width=0.62)
    ax.bar_label(bars, fmt="%g", padding=3)
    ax.axhline(0, color="#626D7C", linewidth=1.5)
    ax.set_xticks(range(len(data)), labels)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#E0E4EA")
    ax.margins(y=0.1)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title(title, fontsize=18)
    handles = [
        Patch(facecolor=color, label=textwrap.fill(f"{label} — {value:g}", 28))
        for color, (label, value) in zip(colors, data)
    ]
    _style_legend(
        ax.legend(
            handles=handles,
            title="Legenda",
            loc="center left",
            bbox_to_anchor=(1.01, 0.5),
            frameon=False,
            fontsize=11,
            alignment="left",
        )
    )
    fig.tight_layout()
    return _to_array(fig)


def render_chart(
    data: list[tuple[str, float]], chart_type: str, title: str | None = None
) -> np.ndarray:
    """Render a chart as an RGB image; title defaults to the chart type name."""
    if not data:
        raise ValueError("Brak danych do wyświetlenia.")
    if chart_type == "pie":
        return _render_pie(data, title or "Wykres kołowy")
    if chart_type == "bar":
        return _render_bar(data, title or "Wykres słupkowy")
    raise ValueError(f"Nieobsługiwany typ wykresu: {chart_type}")


def save_chart(image: np.ndarray, path: str | os.PathLike[str]) -> None:
    """Save an RGB image as PNG."""
    try:
        Image.fromarray(image).save(path, format="PNG")
    except OSError as error:
        raise OSError(f"Nie udało się zapisać wykresu: {error}") from error