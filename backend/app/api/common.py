from typing import Annotated, Any

from fastapi import Depends, Query
from pydantic import BaseModel
from sqlalchemy import Engine, func, select

from app.db.connection import database

Database = Annotated[Engine, Depends(database)]


class Page(BaseModel):
    total: int
    offset: int
    limit: int
    items: list[dict[str, Any]]


class Pagination:
    def __init__(self, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=250)):
        self.offset = offset
        self.limit = limit

    def slice(self, rows):
        return Page(total=len(rows), offset=self.offset, limit=self.limit,
                    items=rows[self.offset:self.offset + self.limit])

    def query(self, conn, query):
        total = conn.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
        rows = conn.execute(query.offset(self.offset).limit(self.limit)).mappings()
        return Page(total=total, offset=self.offset, limit=self.limit, items=list(rows))


Paging = Annotated[Pagination, Depends()]
