import tempfile
import unittest
from pathlib import Path

import numpy as np

from chart_generator import parse_tsv, parse_tsv_text, render_chart, save_chart, sort_data


class ChartGeneratorTests(unittest.TestCase):
    def parse_text(self, text: str) -> list[tuple[str, float]]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dane.tsv"
            path.write_text(text, encoding="utf-8")
            return parse_tsv(path)

    def test_reads_header_utf8_bom_and_decimal_comma(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dane.tsv"
            path.write_text("\ufeffNazwa\tWartość\nŁódź\t12,5\n", encoding="utf-8")
            self.assertEqual(parse_tsv(path), [("Łódź", 12.5)])

    def test_parses_tsv_text_from_editor(self) -> None:
        self.assertEqual(
            parse_tsv_text("Nazwa\tWartość\nŁódź\t12,5\n"),
            [("Łódź", 12.5)],
        )

    def test_sorts_data_by_name_and_value(self) -> None:
        data = [("Gruszki", 8.5), ("Jabłka", 12.0), ("Śliwki", 4.0)]
        self.assertEqual(
            sort_data(data, "name_asc"),
            [("Gruszki", 8.5), ("Jabłka", 12.0), ("Śliwki", 4.0)],
        )
        self.assertEqual(
            sort_data(data, "value_desc"),
            [("Jabłka", 12.0), ("Gruszki", 8.5), ("Śliwki", 4.0)],
        )

    def test_rejects_rows_with_wrong_column_count(self) -> None:
        with self.assertRaisesRegex(ValueError, "Wiersz 2"):
            self.parse_text("Nazwa\tWartość\nZa dużo\tkolumn\tjest\n")

    def test_pie_rejects_negative_values(self) -> None:
        with self.assertRaisesRegex(ValueError, "ujemnych"):
            render_chart([("A", -1.0), ("B", 2.0)], "pie")

    def test_pie_chart_renders(self) -> None:
        image = render_chart([("A", 2.0), ("B", 3.0)], "pie")
        self.assertIsInstance(image, np.ndarray)
        self.assertEqual(image.shape[2], 3)

    def test_bar_chart_can_be_saved_as_png(self) -> None:
        image = render_chart([("A", -2.0), ("B", 3.0)], "bar")
        self.assertIsInstance(image, np.ndarray)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wykres_łódź.png"
            save_chart(image, path)
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
