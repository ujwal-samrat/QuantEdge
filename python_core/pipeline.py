"""Offline demo, quote import or explicitly requested bounded live capture."""

import argparse
import warnings
from collections import Counter
from contextlib import closing
from datetime import UTC, datetime
from getpass import GetPassWarning, getpass
from itertools import islice
from pathlib import Path

from adapters.angel import Angel, master

from .contracts import Contract
from .market import Book, Simulated, collect
from .storage import Historical, Store


def credentials():
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        return {
            k: getpass(k + " (hidden): ")
            for k in ("Authorization", "x-api-key", "x-client-code", "x-feed-token")
        }


def demo(folder):
    with closing(Store(folder / "simulated.duckdb")) as store:
        for name in ("NIFTY", "SENSEX"):
            series = [
                Contract(
                    index=name,
                    expiry="2027-01-05T10:00:00Z",
                    kind=kind,
                    strike_paise=2000000,
                    units_per_lot=10,
                )
                for kind in ("CE", "PE")
            ]
            book = Book(series, "synthetic")
            store.write(collect(Simulated(series, "2027-01-01T09:15:00+05:30"), book))
            print(
                "SIMULATED",
                name,
                len(book.chain("2027-01-01T03:45:02Z").ticks),
                "members",
            )
        store.export(folder / "simulated.parquet")
        print("SIMULATED replay", sum(1 for _ in store.replay()), "ticks")


def ingest(path, folder):
    books = {}

    def checked():
        for t in Historical(path).ticks():
            k = (t.source, t.contract)
            if k not in books:
                books[k] = Book([t.contract], t.source)
            if books[k].accept(t, t.at):
                yield t

    with closing(Store(folder / "history.duckdb")) as store:
        store.write(checked())
        store.export(folder / "history.parquet")
        print(
            "Stored rows by source",
            store.db.execute(
                "SELECT source,count(*) FROM quotes GROUP BY source"
            ).fetchall(),
        )
        print(
            "Quality counts",
            dict(sum((b.issues for b in books.values()), start=Counter())),
        )


def capture(path, keys, limit, folder):
    instruments = master(path)
    selected = {}
    for key in keys:
        segment, token = key.split(":")
        k = (int(segment), token)
        selected[k] = instruments[k]
    if limit <= 0 or any(c.expiry <= datetime.now(UTC) for c in selected.values()):
        raise ValueError("need positive packet count and unexpired contracts")
    book = Book(selected.values(), "market")
    feed = Angel(selected, credentials)
    stored = 0
    with (
        closing(Store(folder / "market.duckdb")) as store,
        closing(feed.ticks()) as stream,
    ):
        try:
            for t in islice(stream, limit):
                if book.accept(t, datetime.now(UTC)):
                    store.write([t])
                    stored += 1
        finally:
            print(
                "Accepted",
                stored,
                "Quality",
                dict(book.issues),
                dict(feed.issues),
                "missing",
                len(book.missing(datetime.now(UTC))),
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="mode", required=True)
    sub.add_parser("demo")
    sub.add_parser("import").add_argument("path")
    replay = sub.add_parser("replay")
    replay.add_argument("dataset", choices=["history", "market", "simulated"])
    replay.add_argument("--speed", type=float, default=0.0)
    live = sub.add_parser("capture")
    live.add_argument("master")
    live.add_argument("keys", nargs="+")
    live.add_argument("--limit", type=int, default=10)
    args = p.parse_args()
    folder = Path("data")
    folder.mkdir(exist_ok=True)
    if args.mode == "demo":
        demo(folder)
    elif args.mode == "replay":
        db_path = folder / (args.dataset + ".duckdb")
        if not db_path.is_file():
            p.error("dataset missing")
        with closing(Store(db_path)) as db:
            for tick in db.replay(args.speed):
                print(tick.model_dump_json(), flush=True)
    elif args.mode == "import":
        ingest(args.path, folder)
    else:
        capture(args.master, args.keys, args.limit, folder)
