"""Local anonymized CSV only. Never print input rows or identifiers."""

import csv
from collections import defaultdict, deque
from datetime import date
from pathlib import Path

from python_core.market import utc


def integer(s):
    if not s.removeprefix("-").isascii() or not s.removeprefix("-").isdigit():
        raise ValueError()
    return int(s)


def load(path, fields):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != fields.split(","):
            raise ValueError("unexpected statement columns")
        for n, r in enumerate(reader, 2):
            if None in r or not all(r.values()):
                raise ValueError(f"invalid row {n}")
            yield n, r


def tradebook(path):
    """FIFO per opaque contract code. Input must start flat and be chronological."""
    books = defaultdict(deque)
    ids = set()
    turnover = fees = gross = wins = losses = matched = 0
    last = None
    for n, r in load(
        path, "fill_id,at,contract_code,side,units,price_paise,fees_paise"
    ):
        try:
            at = utc(r["at"])
            side = {"BUY": 1, "SELL": -1}[r["side"]]
            size, price, cost = (
                integer(r[k]) for k in ("units", "price_paise", "fees_paise")
            )
            if (
                size <= 0
                or price <= 0
                or cost < 0
                or r["fill_id"] in ids
                or (last and at < last)
            ):
                raise ValueError()
        except (ValueError, KeyError):
            raise ValueError(f"invalid tradebook row {n}") from None
        last = at
        ids.add(r["fill_id"])
        turnover += size * price
        fees += cost
        q = books[r["contract_code"]]
        while size and q and q[0][0] != side:
            sign, remaining, entry = q[0]
            amount = min(remaining, size)
            pnl = amount * sign * (price - entry)
            gross += pnl
            matched += amount
            wins += pnl > 0
            losses += pnl < 0
            size -= amount
            q[0][1] -= amount
            if not q[0][1]:
                q.popleft()
        if size:
            q.append([side, size, price])
    if not ids:
        raise ValueError("empty tradebook")
    open_units = sum(item[1] for q in books.values() for item in q)
    return dict(
        fills=len(ids),
        turnover_paise=turnover,
        fees_paise=fees,
        matched_units=matched,
        gross_realized_paise=gross,
        winning_matches=wins,
        losing_matches=losses,
        unmatched_units=open_units,
        net_paise=None if open_units else gross - fees,
    )


def statement(path):
    daily = {}
    for n, r in load(path, "date,gross_paise,fees_paise"):
        try:
            day = date.fromisoformat(r["date"])
            gross, cost = integer(r["gross_paise"]), integer(r["fees_paise"])
            if day in daily or cost < 0:
                raise ValueError()
        except ValueError:
            raise ValueError(f"invalid statement row {n}") from None
        daily[day] = gross - cost
    if not daily:
        raise ValueError("empty statement")
    equity = peak = drawdown = 0
    for day in sorted(daily):
        equity += daily[day]
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
    return dict(
        days=len(daily),
        winning_days=sum(v > 0 for v in daily.values()),
        net_paise=equity,
        max_drawdown_paise=drawdown,
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["tradebook", "statement"])
    parser.add_argument("path")
    args = parser.parse_args()
    print((tradebook if args.kind == "tradebook" else statement)(args.path))
