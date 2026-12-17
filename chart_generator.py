"""TSV parsing and OpenCV-backed chart rendering."""

from __future__ import annotations

import csv
import io
import math
import os
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


_LABEL_HEADERS = {"label", "name", "category", "nazwa", "kategoria"}
_VALUE_HEADERS = {"value", "amount", "number", "wartość", "wartosc", "liczba"}
_COLORS = [
    (58, 124, 192),
    (231, 142, 64),
    (83, 163, 113),
    (203, 91, 93),
    (143, 111, 190),
    (76, 169, 178),
    (211, 177, 69),
    (192, 116, 161),
    (126, 145, 83),
    (119, 133, 157),
    (224, 112, 63),
    (84, 149, 210),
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


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    windows_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for name in ("segoeui.ttf", "arial.ttf"):
        font_path = windows_fonts / name
        if font_path.exists():
            return ImageFont.truetype(str(font_path), size=size)
    return ImageFont.load_default()


def _draw_text(image: np.ndarray, items: list[tuple[str, tuple[int, int], int, tuple[int, int, int]]]) -> np.ndarray:
    pil_image = Image.fromarray(image)
    draw = ImageDraw.Draw(pil_image)
    for text, position, size, color in items:
        draw.text(position, text, font=_font(size), fill=color, anchor="mm")
    return np.asarray(pil_image).copy()


def _wrap_label(text: str, font: ImageFont.FreeTypeFont | ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return [text]

    measure = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if measure.textbbox((0, 0), candidate, font=font)[2] <= max_width:
            current = candidate
            continue
        if current:
            lines.append(current)
        current = ""
        piece = ""
        for character in word:
            candidate_piece = piece + character
            if piece and measure.textbbox((0, 0), candidate_piece, font=font)[2] > max_width:
                lines.append(piece)
                piece = character
            else:
                piece = candidate_piece
        current = piece
    if current:
        lines.append(current)
    return lines


def _draw_wrapped_text(
    image: np.ndarray,
    text: str,
    x: int,
    y: int,
    max_width: int,
    size: int,
    color: tuple[int, int, int],
    line_height: int,
) -> tuple[np.ndarray, int]:
    font = _font(size)
    for line in _wrap_label(text, font, max_width):
        image = _draw_text(image, [(line, (x, y), size, color)])
        y += line_height
    return image, y


def _new_canvas(width: int, height: int) -> np.ndarray:
    return np.full((height, width, 3), (249, 250, 252), dtype=np.uint8)


def _draw_title(image: np.ndarray, title: str) -> np.ndarray:
    return _draw_text(image, [(title, (image.shape[1] // 2, 48), 30, (35, 44, 58))])


def _render_pie(data: list[tuple[str, float]]) -> np.ndarray:
    if any(value < 0 for _, value in data):
        raise ValueError("Wykres kołowy nie obsługuje wartości ujemnych.")
    total = sum(value for _, value in data)
    if total <= 0:
        raise ValueError("Suma wartości na wykresie kołowym musi być większa od zera.")

    legend_x = 620
    legend_width = 330
    legend_font = _font(16)
    legend_rows: list[tuple[str, int, int]] = []
    for label, value in data:
        text = f"{label} — {value:g} ({value / total:.1%})"
        lines = _wrap_label(text, legend_font, legend_width)
        legend_rows.append((text, len(lines), len(lines) * 25 + 8))
    height = max(680, 145 + sum(row[2] for row in legend_rows))
    image = _draw_title(_new_canvas(1000, height), "Wykres kołowy")

    center = (320, height // 2)
    radius = min(225, (height - 150) // 2)
    angle = -90.0
    for index, (_, value) in enumerate(data):
        if value == 0:
            continue
        sweep = value / total * 360
        end_angle = angle + sweep
        steps = max(2, int(sweep / 2))
        arc = [
            (
                int(center[0] + radius * math.cos(math.radians(angle + sweep * step / steps))),
                int(center[1] + radius * math.sin(math.radians(angle + sweep * step / steps))),
            )
            for step in range(steps + 1)
        ]
        points = np.array([center, *arc], dtype=np.int32)
        cv2.fillPoly(image, [points], _COLORS[index % len(_COLORS)])
        angle = end_angle

    y = (height - sum(row[2] for row in legend_rows)) // 2
    for index, (text, line_count, row_height) in enumerate(legend_rows):
        color = _COLORS[index % len(_COLORS)]
        cv2.rectangle(image, (legend_x, y + 3), (legend_x + 18, y + 21), color, thickness=-1)
        baseline = y + 12
        font = _font(16)
        for line in _wrap_label(text, font, legend_width):
            image = _draw_text(image, [(line, (legend_x + 190, baseline), 16, (52, 61, 75))])
            baseline += 25
        y += row_height
    return image


def _render_bar(data: list[tuple[str, float]]) -> np.ndarray:
    count = len(data)
    width = max(1000, min(3000, 170 + count * 100))
    height = 760
    image = _draw_title(_new_canvas(width, height), "Wykres słupkowy")

    left, right, top, bottom = 95, 45, 130, 570
    plot_width = width - left - right
    plot_height = bottom - top
    values = [value for _, value in data]
    minimum, maximum = min(0.0, min(values)), max(0.0, max(values))
    if minimum == maximum:
        maximum = 1.0
    padding = (maximum - minimum) * 0.08
    minimum -= padding
    maximum += padding

    for step in range(6):
        value = minimum + (maximum - minimum) * step / 5
        y = int(top + (maximum - value) / (maximum - minimum) * plot_height)
        cv2.line(image, (left, y), (width - right, y), (224, 228, 234), 1)
        image = _draw_text(image, [(f"{value:.3g}", (left - 40, y), 13, (93, 102, 116))])

    zero_y = int(top + (maximum - 0) / (maximum - minimum) * plot_height)
    cv2.line(image, (left, zero_y), (width - right, zero_y), (98, 109, 124), 2)
    slot_width = plot_width / count
    for index, (label, value) in enumerate(data):
        center_x = int(left + slot_width * (index + 0.5))
        value_y = int(top + (maximum - value) / (maximum - minimum) * plot_height)
        bar_width = max(4, min(70, int(slot_width * 0.62)))
        color = _COLORS[index % len(_COLORS)]
        cv2.rectangle(
            image,
            (center_x - bar_width // 2, min(zero_y, value_y)),
            (center_x + bar_width // 2, max(zero_y, value_y)),
            color,
            thickness=-1,
        )
        value_label_y = max(top - 16, value_y - 15) if value >= 0 else min(bottom + 18, value_y + 18)
        image = _draw_text(image, [(f"{value:g}", (center_x, value_label_y), 13, (52, 61, 75))])
        image, _ = _draw_wrapped_text(
            image,
            label,
            center_x,
            bottom + 45,
            max(24, int(slot_width - 8)),
            13,
            (52, 61, 75),
            18,
        )

    legend_x, legend_y = width - 190, 96
    cv2.rectangle(image, (legend_x, legend_y - 9), (legend_x + 18, legend_y + 9), _COLORS[0], -1)
    image = _draw_text(image, [("Wartość", (legend_x + 67, legend_y), 15, (52, 61, 75))])
    return image


def render_chart(data: list[tuple[str, float]], chart_type: str) -> np.ndarray:
    """Render a chart as an RGB image using OpenCV for chart geometry."""
    if not data:
        raise ValueError("Brak danych do wyświetlenia.")
    if chart_type == "pie":
        return _render_pie(data)
    if chart_type == "bar":
        return _render_bar(data)
    raise ValueError(f"Nieobsługiwany typ wykresu: {chart_type}")


def save_chart(image: np.ndarray, path: str | os.PathLike[str]) -> None:
    """Save an RGB image as PNG, including paths containing non-ASCII characters."""
    success, encoded = cv2.imencode(".png", cv2.cvtColor(image, cv2.COLOR_RGB2BGR))
    if not success:
        raise OSError("Nie udało się zakodować wykresu do formatu PNG.")
    try:
        encoded.tofile(path)
    except OSError as error:
        raise OSError(f"Nie udało się zapisać wykresu: {error}") from error
