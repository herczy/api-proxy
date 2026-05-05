import json
import multiprocessing
import os
from datetime import datetime
from typing import Callable

import click
import dateparser
from gunicorn.app.base import BaseApplication

from api_audit.database import Database, Filter
from api_audit.proxy import make_application

pass_database = click.make_pass_decorator(Database)


class GunicornEmbedder(BaseApplication):
    def __init__(
        self, app: Callable, *, host: str, port: int, workers: int | None = None
    ):
        self._application = app
        self._host = host
        self._port = port
        self._workers = workers

        super().__init__()

    def load_config(self):
        if self._workers is None:
            workers = multiprocessing.cpu_count() * 2 + 1

        else:
            workers = self._workers

        self.cfg.set("bind", f"{self._host}:{self._port}")
        self.cfg.set("workers", workers)
        self.cfg.set("timeout", 30)
        self.cfg.set("accesslog", "-")

    def load(self):
        return self._application


@click.group()
@click.option(
    "-d",
    "--database",
    default="./audit.sqlite3",
    show_default=True,
    help="HTTP request audit database path",
)
@click.pass_context
def main(context: click.Context, database: os.PathLike | str) -> None:
    """API auditing tool"""
    context.obj = Database(database)


@main.command("serve")
@click.option(
    "-H", "--host", default="127.0.0.1", show_default=True, help="MITM proxy bind host"
)
@click.option(
    "-p", "--port", default=8080, show_default=True, help="MITM proxy bind port"
)
@click.option("-w", "--workers", type=int, help="Number of workers")
@click.argument("target", required=True, type=str)
@pass_database
def main_serve(
    db: Database, host: str, port: int, target: str, workers: int | None
) -> None:
    """Start MITM proxy server."""
    GunicornEmbedder(
        make_application(target, db), host=host, port=port, workers=workers
    ).run()


@main.command("filter")
@click.option(
    "-u",
    "--url",
    type=str,
    help="Filter by URL (use --url-mode to specify matching mode)",
)
@click.option(
    "-c",
    "--code",
    type=int,
    help="Filter by HTTP status code",
)
@click.option(
    "--start",
    help="Filter entries on or after this datetime (ISO format, e.g., 2024-01-15 or 2024-01-15T10:30:00)",
)
@click.option(
    "--end",
    help="Filter entries before this datetime (ISO format, e.g., 2024-01-15 or 2024-01-15T10:30:00)",
)
@pass_database
def main_filter(
    db: Database,
    url: str | None,
    code: int | None,
    start: datetime | str | None,
    end: datetime | str | None,
) -> None:
    """List the database entries filtered with the given filters."""

    f = Filter()

    if start is not None:
        assert isinstance(start, str)
        start = dateparser.parse(start)

    if end is not None:
        assert isinstance(end, str)
        end = dateparser.parse(end)

    if start is not None:
        f = f.range(start, end)

    if url is not None:
        if url[:1] == "=":
            url_mode = "exact"
            url = url[1:]

        else:
            url_mode = "prefix"

        f = f.url(url, mode=url_mode)

    if code is not None:
        f = f.code(code)

    for entry in db.filter(f):
        row = entry.as_dict()
        print(json.dumps(row))


if __name__ == "__main__":
    exit(main())
