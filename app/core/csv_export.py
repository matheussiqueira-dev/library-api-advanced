import csv
import io
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from app.models.book import Book

CSV_COLUMNS = (
    "id",
    "title",
    "author",
    "year",
    "isbn",
    "language",
    "page_count",
    "status",
    "description",
    "cover_url",
    "created_at",
)

# Spreadsheet apps evaluate cells that start with these characters as formulas.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def neutralize_cell(value: Any) -> str:
    """Render a value as text that spreadsheet apps will not evaluate as a formula."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    text = str(value)
    if isinstance(value, str) and text.startswith(_FORMULA_PREFIXES):
        return "'" + text
    return text


def books_to_csv(books: Iterable[Book]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    for book in books:
        writer.writerow([neutralize_cell(getattr(book, column)) for column in CSV_COLUMNS])
    return buffer.getvalue()
