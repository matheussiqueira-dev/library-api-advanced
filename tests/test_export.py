import csv
import io

import pytest

from app.core.csv_export import CSV_COLUMNS, neutralize_cell

BOOKS = "/api/v1/books/"
EXPORT = "/api/v1/books/export.csv"


def parse(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


@pytest.mark.asyncio
async def test_export_csv_headers_and_rows(client, make_book):
    await client.post(BOOKS, json=make_book(title="Dom Casmurro", author="Machado de Assis"))
    await client.post(BOOKS, json=make_book(title="Iracema", author="José de Alencar"))

    response = await client.get(EXPORT, params={"sort": "title", "order": "asc"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == 'attachment; filename="books.csv"'
    assert response.headers["x-total-count"] == "2"
    assert response.text.splitlines()[0] == ",".join(CSV_COLUMNS)
    rows = parse(response.text)
    assert [row["title"] for row in rows] == ["Dom Casmurro", "Iracema"]
    assert rows[1]["author"] == "José de Alencar"
    assert rows[0]["status"] == "available"


@pytest.mark.asyncio
async def test_export_csv_applies_filters(client, make_book):
    await client.post(BOOKS, json=make_book(title="Old", year=1900))
    await client.post(BOOKS, json=make_book(title="New", year=2020))

    response = await client.get(EXPORT, params={"year_min": 2000})

    assert [row["title"] for row in parse(response.text)] == ["New"]
    assert response.headers["x-total-count"] == "1"


@pytest.mark.asyncio
async def test_export_csv_empty_catalog_has_only_header(client):
    response = await client.get(EXPORT)

    assert response.status_code == 200
    assert parse(response.text) == []
    assert response.text == ",".join(CSV_COLUMNS) + "\r\n"


@pytest.mark.asyncio
async def test_export_csv_rejects_inverted_year_range(client):
    response = await client.get(EXPORT, params={"year_min": 2020, "year_max": 2000})

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_export_csv_neutralizes_formulas(client, make_book):
    await client.post(BOOKS, json=make_book(title='=HYPERLINK("x")', author="@author"))

    rows = parse((await client.get(EXPORT)).text)

    assert rows[0]["title"] == '\'=HYPERLINK("x")'
    assert rows[0]["author"] == "'@author"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, ""),
        (-5, "-5"),
        ("+1", "'+1"),
        ("-1", "'-1"),
        ("\tcell", "'\tcell"),
        ("plain", "plain"),
    ],
)
def test_neutralize_cell(value, expected):
    assert neutralize_cell(value) == expected
