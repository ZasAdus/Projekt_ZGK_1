# Wykresy z plików TSV

Prosta aplikacja desktopowa do tworzenia wykresów kołowych i słupkowych z plików TSV. Interfejs jest zbudowany w Tkinterze, a geometria wykresów jest rysowana w OpenCV. Pillow odpowiada za czytelne opisy, również z polskimi znakami.

## Wymagania i uruchomienie

- Python 3.10 lub nowszy
- Tkinter (na Windows jest dołączony do standardowej instalacji Pythona)

W katalogu projektu uruchom:

```powershell
python -m pip install -r requirements.txt
python main.py
```

## Format pliku

Plik powinien być zapisany jako UTF-8 i zawierać dwie kolumny rozdzielone tabulatorem: nazwę kategorii i wartość liczbową. Nagłówek jest opcjonalny.

```tsv
Kategoria	Wartość
Jabłka	12
Gruszki	8,5
Śliwki	4
```

Wartości mogą używać kropki lub przecinka dziesiętnego. Wykres słupkowy obsługuje wartości ujemne; wykres kołowy wymaga wartości nieujemnych, których suma jest większa od zera.

Wybierz plik w oknie aplikacji. Jego treść pojawi się w edytorze po prawej stronie; separator kolumn jest widoczny jako `→` (klawisz Tab wstawia separator). Możesz zmienić dane, a wykres zostanie wygenerowany z aktualnej zawartości edytora. Lista **Sortuj wykres** pozwala sortować dane według nazwy lub wartości; nie zmienia kolejności w pliku. Użyj **Zapisz zmiany**, aby zapisać edycję do pliku TSV. Gotowy podgląd można zapisać do pliku PNG.

## Przykładowe pliki

W folderze `examples` znajdziesz przykładowe dane:

- `przyklad_wydatki.tsv` — wydatki w kategoriach, odpowiednie do wykresu kołowego.
- `przyklad_wyniki.tsv` — miesięczne wyniki z wartościami ujemnymi, odpowiednie do wykresu słupkowego.
