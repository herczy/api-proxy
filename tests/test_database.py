from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Query, Session

from api_audit.database import Audit, Database, Filter


def dump_audit_query(q: Query[Audit]) -> list[dict[str, Any]]:
    return [
        {
            "url": row.url,
            "code": row.code,
            "content": row.content,
            "method": row.method,
            "request_headers": row.request_headers,
            "request_body": row.request_body,
        }
        for row in q
    ]


def dump_audit(eng: Engine) -> list[dict[str, Any]]:
    with Session(eng) as session:
        return dump_audit_query(session.query(Audit))


@pytest.fixture
def engine() -> Engine:
    eng = create_engine("sqlite:///:memory:")
    Audit.metadata.create_all(eng)
    return eng


def test_database_test_audit_creation(engine: Engine) -> None:
    with Session(engine) as session:
        created = datetime(2023, 1, 1, 12, 0, 0)
        audit = Audit(
            created=created,
            url="http://example.com/test",
            code=200,
            content="Success",
            method="GET",
            request_headers="{}",
            request_body="",
        )

        session.add(audit)
        session.commit()

    assert dump_audit(engine) == [
        {
            "url": "http://example.com/test",
            "code": 200,
            "content": "Success",
            "method": "GET",
            "request_headers": "{}",
            "request_body": "",
        }
    ]


def test_filter_range_with_end(engine: Engine) -> None:
    with Session(engine) as session:
        session.add(
            Audit(
                created=datetime(2023, 1, 1),
                url="a",
                code=200,
                content="x",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.add(
            Audit(
                created=datetime(2023, 6, 1),
                url="b",
                code=200,
                content="y",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.add(
            Audit(
                created=datetime(2023, 12, 1),
                url="c",
                code=200,
                content="z",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.commit()

    f = Filter().range(datetime(2023, 3, 1), datetime(2023, 9, 1))
    result = dump_audit_query(f.apply(session.query(Audit)))
    assert result == [
        {
            "url": "b",
            "code": 200,
            "content": "y",
            "method": "GET",
            "request_body": "",
            "request_headers": "{}",
        }
    ]


def test_filter_range_start_only(engine: Engine) -> None:
    with Session(engine) as session:
        session.add(
            Audit(
                created=datetime(2023, 1, 1),
                url="a",
                code=200,
                content="x",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.add(
            Audit(
                created=datetime(2023, 6, 1),
                url="b",
                code=200,
                content="y",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.commit()

    f = Filter().range(datetime(2023, 3, 1))
    result = dump_audit_query(f.apply(session.query(Audit)))
    assert result == [
        {
            "url": "b",
            "code": 200,
            "content": "y",
            "method": "GET",
            "request_body": "",
            "request_headers": "{}",
        }
    ]


def test_filter_url_prefix(engine: Engine) -> None:
    with Session(engine) as session:
        session.add(
            Audit(
                created=datetime(2023, 1, 1),
                url="http://example.com/a",
                code=200,
                content="x",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.add(
            Audit(
                created=datetime(2023, 1, 1),
                url="http://example.com/b",
                code=200,
                content="y",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.add(
            Audit(
                created=datetime(2023, 1, 1),
                url="http://other.com/a",
                code=200,
                content="z",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.commit()

    f = Filter().url("http://example.com/")
    result = dump_audit_query(f.apply(session.query(Audit)))
    assert result == [
        {
            "url": "http://example.com/a",
            "code": 200,
            "content": "x",
            "method": "GET",
            "request_body": "",
            "request_headers": "{}",
        },
        {
            "url": "http://example.com/b",
            "code": 200,
            "content": "y",
            "method": "GET",
            "request_body": "",
            "request_headers": "{}",
        },
    ]


def test_filter_url_exact(engine: Engine) -> None:
    with Session(engine) as session:
        session.add(
            Audit(
                created=datetime(2023, 1, 1),
                url="http://example.com/a",
                code=200,
                content="x",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.add(
            Audit(
                created=datetime(2023, 1, 1),
                url="http://example.com/b",
                code=200,
                content="y",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.commit()

    f = Filter().url("http://example.com/a", mode="exact")
    result = dump_audit_query(f.apply(session.query(Audit)))
    assert result == [
        {
            "url": "http://example.com/a",
            "code": 200,
            "content": "x",
            "method": "GET",
            "request_body": "",
            "request_headers": "{}",
        }
    ]


def test_filter_code(engine: Engine) -> None:
    with Session(engine) as session:
        session.add(
            Audit(
                created=datetime(2023, 1, 1),
                url="a",
                code=200,
                content="x",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.add(
            Audit(
                created=datetime(2023, 1, 1),
                url="b",
                code=404,
                content="y",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.commit()

    f = Filter().code(404)
    result = dump_audit_query(f.apply(session.query(Audit)))
    assert result == [
        {
            "url": "b",
            "code": 404,
            "content": "y",
            "method": "GET",
            "request_body": "",
            "request_headers": "{}",
        }
    ]


def test_filter_apply_no_filter(engine: Engine) -> None:
    with Session(engine) as session:
        session.add(
            Audit(
                created=datetime(2023, 1, 1),
                url="a",
                code=200,
                content="x",
                method="GET",
                request_headers="{}",
                request_body="",
            )
        )
        session.commit()

    f = Filter()
    result = dump_audit_query(f.apply(session.query(Audit)))
    assert result == [
        {
            "url": "a",
            "code": 200,
            "content": "x",
            "method": "GET",
            "request_body": "",
            "request_headers": "{}",
        }
    ]


def test_database_add(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    db = Database(db_path)
    db.add(
        "http://example.com/test",
        200,
        "Success",
        method="GET",
        request_headers="{}",
        request_body="",
    )

    audits = dump_audit(db._engine)
    assert audits == [
        {
            "url": "http://example.com/test",
            "code": 200,
            "content": "Success",
            "method": "GET",
            "request_headers": "{}",
            "request_body": "",
        }
    ]
