"""Source-independent quality checks. Each book belongs to one feed and expiry."""

from collections import Counter
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

from pydantic import TypeAdapter

from .contracts import Contract, Instant, OptionChain, OptionTick

IST = ZoneInfo("Asia/Kolkata")
utc = TypeAdapter(Instant).validate_python


class Provider(Protocol):
    def ticks(self) -> Iterator[OptionTick]: ...


class Simulated:
    def __init__(self, contracts: Iterable[Contract], start: datetime, steps=3):
        self.contracts, self.start, self.steps = tuple(contracts), utc(start), steps

    def ticks(self):
        for i in range(self.steps):
            for j, c in enumerate(self.contracts):
                bid = 1000 + 5 * (i + j)
                yield OptionTick(
                    contract=c,
                    at=self.start + timedelta(seconds=i),
                    source="synthetic",
                    bid_paise=bid,
                    ask_paise=bid + 10,
                )


class Book:
    def __init__(self, contracts, source, max_age=timedelta(seconds=5)):
        self.expected = tuple(contracts)
        keys = {(c.index, c.expiry, c.units_per_lot) for c in self.expected}
        if (
            len(keys) != 1
            or len(set(self.expected)) != len(self.expected)
            or max_age <= timedelta()
        ):
            raise ValueError("need unique contracts for one series and positive age")
        self.source, self.max_age = source, max_age
        self.latest = {}
        self.issues = Counter()

    def accept(self, t: OptionTick, now: datetime):
        now = utc(now)
        c = t.contract
        prev = self.latest.get(c)
        if t.source != self.source or c not in self.expected:
            reason = "unexpected"
        elif t.at > now:
            reason = "future"
        elif prev and t.at < prev.at:
            reason = "out_of_order"
        elif (
            prev
            and t.at == prev.at
            and (t.bid_paise, t.ask_paise) == (prev.bid_paise, prev.ask_paise)
        ):
            reason = "duplicate"
        elif now - t.at > self.max_age:
            reason = "stale"
        else:
            if prev and t.at - prev.at > self.max_age:
                self.issues["gap"] += 1
            self.latest[c] = t
            return True
        self.issues[reason] += 1
        return False

    def missing(self, now):
        now = utc(now)
        return tuple(
            c
            for c in self.expected
            if c not in self.latest
            or not self.latest[c].at <= now < c.expiry
            or now - self.latest[c].at > self.max_age
        )

    def chain(self, now):
        if self.missing(now):
            raise ValueError("missing or stale series members")
        return OptionChain(at=now, ticks=tuple(self.latest[c] for c in self.expected))


def collect(provider: Provider, book: Book, clock=lambda: datetime.now(UTC)):
    for tick in provider.ticks():
        if book.accept(tick, clock() if tick.source == "market" else tick.at):
            yield tick
