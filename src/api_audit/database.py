import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Self

from sqlalchemy import ColumnElement, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Query, Session, mapped_column
from sqlalchemy.sql.expression import and_
from sqlalchemy.types import String, Text


class Base(DeclarativeBase):
    pass


class Audit(Base):
    __tablename__ = "http_audit"

    #: Audit entry ID
    id: Mapped[int] = mapped_column(autoincrement=True, primary_key=True)

    #: Request date
    created: Mapped[datetime] = mapped_column(nullable=False)

    #: HTTP method (GET, POST, etc.)
    method: Mapped[str] = mapped_column(String(8), nullable=False)

    #: Request headers (stored as JSON string)
    request_headers: Mapped[str] = mapped_column(Text(), nullable=False)

    #: Request body/content
    request_body: Mapped[str] = mapped_column(Text(), nullable=True)

    #: URL that was requested
    url: Mapped[str] = mapped_column(String(256), nullable=False)

    #: Response code
    code: Mapped[int] = mapped_column(nullable=False)

    #: Response content
    content: Mapped[str] = mapped_column(Text(), nullable=False)

    def as_dict(self) -> dict[str, Any]:
        def _as_json(k: str) -> str | dict[str, Any]:
            try:
                return json.loads(k)

            except ValueError:
                return k

        return {
            "created": self.created.isoformat(),
            "method": self.method,
            "request_headers": json.loads(self.request_headers),
            "request_body": (
                _as_json(self.request_body) if self.request_body is not None else None
            ),
            "url": self.url,
            "code": self.code,
            "content": _as_json(self.content),
        }


class Filter:
    def __init__(self, filter: ColumnElement[bool] | None = None, /) -> None:
        self._filter = filter

    def _and(
        self, current: ColumnElement[bool] | None, other: ColumnElement[bool]
    ) -> ColumnElement[bool]:
        if current is None:
            return other

        return and_(current, other)

    def range(self, start: datetime, end: datetime | None = None) -> Self:
        result = self._and(self._filter, Audit.created >= start)
        if end is not None:
            result = self._and(result, Audit.created <= end)

        return type(self)(result)

    def url(self, url: str, /, *, mode: Literal["prefix", "exact"] = "prefix") -> Self:
        filter: ColumnElement[bool]
        match mode:
            case "prefix":
                filter = Audit.url.like(f"{url}%")

            case "exact":
                filter = Audit.url == url

        return type(self)(self._and(self._filter, filter))

    def code(self, code: int, /) -> Self:
        return type(self)(self._and(self._filter, Audit.code == code))

    def apply(self, q: Query[Audit], /) -> Query[Audit]:
        if self._filter is None:
            return q

        return q.where(self._filter)


class Database:
    def __init__(self, path: os.PathLike | str, /) -> None:
        self._path = Path(path)
        self._engine = create_engine(f"sqlite:///{self._path}")
        Base.metadata.create_all(self._engine)
        self._session = Session(self._engine)

    @property
    def path(self) -> Path:
        return self._path

    def add(
        self,
        url: str,
        code: int,
        content: str,
        /,
        *,
        method: str = "GET",
        request_headers: dict[str, Any] | None = None,
        request_body: str | None = None,
        created: datetime | None = None,
    ) -> None:
        if created is None:
            created = datetime.now()

        with self._session.begin():
            self._session.add(
                Audit(
                    created=created,
                    url=url,
                    code=code,
                    content=content,
                    method=method,
                    request_headers=json.dumps(request_headers),
                    request_body=request_body,
                )
            )

    def filter(self, f: Filter, /) -> Query[Audit]:
        return f.apply(self._session.query(Audit))
