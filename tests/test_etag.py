import pytest

from app.core.etag import compute_etag, if_none_match_matches

BOOKS = "/api/v1/books/"


def test_compute_etag_is_quoted_and_stable():
    tag = compute_etag(b'{"id":1}')
    assert tag.startswith('"') and tag.endswith('"')
    assert len(tag) == 34
    assert tag == compute_etag(b'{"id":1}')
    assert tag != compute_etag(b'{"id":2}')


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        (None, False),
        ("", False),
        ('"abc"', True),
        ('W/"abc"', True),
        ('"other", "abc"', True),
        ('"other"', False),
        ("*", True),
        ("abc", False),
    ],
)
def test_if_none_match_uses_weak_comparison(header, expected):
    assert if_none_match_matches(header, '"abc"') is expected


@pytest.mark.asyncio
async def test_read_book_returns_etag_and_revalidation_headers(client, make_book):
    created = (await client.post(BOOKS, json=make_book(title="Iracema"))).json()

    response = await client.get(f"{BOOKS}{created['id']}")

    assert response.status_code == 200
    assert response.json()["title"] == "Iracema"
    assert response.headers["etag"] == compute_etag(response.content)
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["content-type"] == "application/json"


@pytest.mark.asyncio
async def test_read_book_returns_304_when_etag_matches(client, make_book):
    created = (await client.post(BOOKS, json=make_book())).json()
    first = await client.get(f"{BOOKS}{created['id']}")

    second = await client.get(
        f"{BOOKS}{created['id']}", headers={"If-None-Match": first.headers["etag"]}
    )

    assert second.status_code == 304
    assert second.content == b""
    assert second.headers["etag"] == first.headers["etag"]
    assert second.headers["x-content-type-options"] == "nosniff"


@pytest.mark.asyncio
async def test_etag_changes_after_update(client, make_book):
    created = (await client.post(BOOKS, json=make_book(title="Old"))).json()
    url = f"{BOOKS}{created['id']}"
    before = await client.get(url)

    await client.put(url, json={"title": "New"})
    after = await client.get(url, headers={"If-None-Match": before.headers["etag"]})

    assert after.status_code == 200
    assert after.json()["title"] == "New"
    assert after.headers["etag"] != before.headers["etag"]


@pytest.mark.asyncio
async def test_missing_book_has_no_etag(client):
    response = await client.get(f"{BOOKS}999999", headers={"If-None-Match": "*"})

    assert response.status_code == 404
    assert "etag" not in response.headers
