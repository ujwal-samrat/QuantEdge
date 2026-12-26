"""Flat quote files. Use only local trusted data paths."""

import csv
from contextlib import closing
from itertools import batched
from pathlib import Path
from time import sleep

import duckdb

from .contracts import Contract, OptionTick

FIELDS = "at,index,expiry,strike_paise,kind,units_per_lot,bid_paise,ask_paise".split(
    ","
)
COLUMNS = FIELDS + ["source", "id"]


def connect(path=":memory:"):
    db = duckdb.connect(str(path), config={"threads": 2, "memory_limit": "384MB"})
    db.execute("SET TimeZone='UTC'")
    return db


def rows(cursor):
    names = [d[0] for d in cursor.description]
    while batch := cursor.fetchmany(512):
        for values in batch:
            yield dict(zip(names, values, strict=True))


def parse(row):
    if (
        not set(FIELDS) <= row.keys()
        or row.keys() - set(COLUMNS)
        or any(v is None for v in row.values())
    ):
        raise ValueError("missing or unexpected field")
    r = dict(row)
    for k in ("strike_paise", "units_per_lot", "bid_paise", "ask_paise"):
        if isinstance(r[k], str) and r[k].isascii() and r[k].isdigit():
            r[k] = int(r[k])
    c = Contract(**{k: r.pop(k) for k in FIELDS[1:6]})
    r.setdefault("source", "historical")
    return OptionTick(contract=c, **r)


class Historical:
    def __init__(self, path):
        self.path = Path(path)

    def ticks(self):
        if self.path.suffix.lower() == ".csv":
            with self.path.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                names = reader.fieldnames or []
                if (
                    len(names) != len(set(names))
                    or not set(FIELDS) <= set(names)
                    or set(names) - set(COLUMNS)
                ):
                    raise ValueError("invalid quote header")
                for r in reader:
                    yield parse(r)
        elif self.path.suffix.lower() == ".parquet":
            with closing(connect()) as db:
                for r in rows(
                    db.execute("SELECT * FROM read_parquet(?)", [str(self.path)])
                ):
                    yield parse(r)
        else:
            raise ValueError("expected CSV or Parquet")


def values(t):
    return (
        t.at,
        t.contract.index,
        t.contract.expiry,
        t.contract.strike_paise,
        t.contract.kind,
        t.contract.units_per_lot,
        t.bid_paise,
        t.ask_paise,
        t.source,
        t.id,
    )


class Store:
    def __init__(self, path):
        self.db = connect(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS quotes(
        "at" TIMESTAMPTZ, "index" VARCHAR, expiry TIMESTAMPTZ, strike_paise BIGINT,
        kind VARCHAR, units_per_lot BIGINT, bid_paise BIGINT, ask_paise BIGINT,
        source VARCHAR, id UUID PRIMARY KEY, seq BIGINT,
        UNIQUE("at","index",expiry,strike_paise,kind,units_per_lot,bid_paise,ask_paise,source))""")

    def close(self):
        self.db.close()

    def write(self, ticks):
        # Finite input. Roll back the entire import if any row is malformed.
        self.db.execute("BEGIN")
        try:
            n = self.db.execute("SELECT coalesce(max(seq),0) FROM quotes").fetchone()[0]
            for batch in batched(ticks, 256):
                args = [(*values(t), i) for i, t in enumerate(batch, n + 1)]
                self.db.execute(
                    "INSERT INTO quotes VALUES "
                    + ",".join(["(?,?,?,?,?,?,?,?,?,?,?)"] * len(args))
                    + ' ON CONFLICT ("at","index",expiry,strike_paise,kind,units_per_lot,bid_paise,ask_paise,source) DO NOTHING',
                    [x for a in args for x in a],
                )
                n += len(batch)
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def export(self, path):
        self.db.execute(
            'COPY (SELECT * EXCLUDE(seq) FROM quotes ORDER BY "at",seq) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)',
            [str(path)],
        )

    def replay(self, speed=0, wait=sleep):
        if speed < 0:
            raise ValueError("negative speed")
        prev = None
        cursor = self.db.cursor()
        with closing(cursor):
            for r in rows(
                cursor.execute('SELECT * EXCLUDE(seq) FROM quotes ORDER BY "at",seq')
            ):
                tick = parse(r)
                if prev and speed:
                    wait((tick.at - prev).total_seconds() / speed)
                prev = tick.at
                yield tick
