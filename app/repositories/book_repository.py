from typing import Any

from sqlalchemy import Column, func, or_, select

from app.models.book import Book
from app.repositories.base import BaseRepository


class BookRepository(BaseRepository[Book]):
    def __init__(self, db):
        super().__init__(Book, db)

    async def get_by_isbn(self, isbn: str) -> Book | None:
        query = select(Book).where(Book.isbn == isbn)
        result = await self.db.execute(query)
        return result.scalars().first()

    async def search_books(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        q: str | None = None,
        author: str | None = None,
        year: int | None = None,
        year_min: int | None = None,
        year_max: int | None = None,
        sort: str = "created_at",
        order: str = "desc",
    ) -> tuple[list[Book], int]:
        conditions = []
        if q:
            search = f"%{q.strip()}%"
            conditions.append(or_(Book.title.ilike(search), Book.author.ilike(search)))
        if author:
            conditions.append(Book.author.ilike(f"%{author.strip()}%"))
        if year is not None:
            conditions.append(Book.year == year)
        if year_min is not None:
            conditions.append(Book.year >= year_min)
        if year_max is not None:
            conditions.append(Book.year <= year_max)

        # Count
        count_stmt = select(func.count()).select_from(Book)
        if conditions:
            count_stmt = count_stmt.where(*conditions)
        total = await self.db.scalar(count_stmt)

        # Sort
        sort_map: dict[str, Column[Any]] = {
            "title": Book.title,
            "author": Book.author,
            "year": Book.year,
            "created_at": Book.created_at,
        }
        sort_column = sort_map.get(sort, Book.created_at)
        # The primary key breaks ties so offset pages never repeat or skip rows.
        if order == "asc":
            order_by = (sort_column.asc(), Book.id.asc())
        else:
            order_by = (sort_column.desc(), Book.id.desc())

        # Query
        stmt = select(Book)
        if conditions:
            stmt = stmt.where(*conditions)
        stmt = stmt.order_by(*order_by).offset(skip).limit(limit)

        result = await self.db.execute(stmt)
        return list(result.scalars().all()), int(total or 0)
