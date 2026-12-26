"""Immutable Phase 0 messages. Monetary amounts are integer INR paise."""
from datetime import UTC, datetime
from typing import Annotated, Literal, Self
from uuid import uuid4

from pydantic import (
    AfterValidator, AwareDatetime, BaseModel, BeforeValidator, ConfigDict,
    Field, StringConstraints, UUID4, model_validator,
)

Positive = Annotated[int, Field(strict=True, gt=0)]
Nonnegative = Annotated[int, Field(strict=True, ge=0)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Index = Literal["NIFTY", "SENSEX"]


def explicit_time(value: object) -> object:
    if isinstance(value, datetime) or (isinstance(value, str) and "T" in value):
        return value
    raise ValueError("expected aware datetime or ISO timestamp with T and offset")


Instant = Annotated[AwareDatetime, BeforeValidator(explicit_time),
                    AfterValidator(lambda t: t.astimezone(UTC))]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Event(Model):
    id: UUID4 = Field(default_factory=uuid4)
    at: Instant


class Contract(Model):
    index: Index
    expiry: Instant
    strike_paise: Positive
    kind: Literal["CE", "PE"]
    units_per_lot: Positive


class OptionTick(Event):
    contract: Contract
    source: Literal["synthetic", "historical", "market"]
    bid_paise: Nonnegative
    ask_paise: Positive

    @model_validator(mode="after")
    def check_quote(self) -> Self:
        if self.bid_paise > self.ask_paise or self.at >= self.contract.expiry:
            raise ValueError("crossed quote or expired contract")
        return self


class OptionChain(Event):
    ticks: tuple[OptionTick, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check_snapshot(self) -> Self:
        first = self.ticks[0]
        seen, ids = set(), {self.id}
        for tick in self.ticks:
            c = tick.contract
            key = (c.strike_paise, c.kind)
            if (c.index != first.contract.index or c.expiry != first.contract.expiry
                    or c.units_per_lot != first.contract.units_per_lot
                    or tick.source != first.source or not tick.at <= self.at < c.expiry
                    or key in seen or tick.id in ids):
                raise ValueError("inconsistent, duplicate or mistimed chain member")
            seen.add(key)
            ids.add(tick.id)
        return self


class Intent(Event):
    contract: Contract
    side: Literal["BUY", "SELL"]
    lots: Positive
    limit_paise: Positive

    @model_validator(mode="after")
    def check_expiry(self) -> Self:
        if self.at >= self.contract.expiry:
            raise ValueError("intent must precede expiry")
        return self


class TradeRecommendation(Intent):
    chain_id: UUID4
    rationale: Text
    estimated_cost_paise: Nonnegative
    estimated_slippage_paise: Nonnegative
    uncertainty: Text


class RiskVerdict(Event):
    recommendation_id: UUID4
    decision: Literal["ALLOW", "DENY"]
    reason: Text


class OrderRequest(Intent):
    mode: Literal["paper"] = "paper"
    recommendation_id: UUID4
    risk_verdict_id: UUID4
    human_approval_id: UUID4

    @model_validator(mode="after")
    def check_refs(self) -> Self:
        if len({self.id, self.recommendation_id, self.risk_verdict_id,
                self.human_approval_id}) != 4:
            raise ValueError("order references must be distinct")
        return self


class OrderResult(Event):
    mode: Literal["paper"] = "paper"
    order_id: UUID4
    status: Literal["FILLED", "REJECTED"]
    filled_lots: Nonnegative
    fill_paise: Positive | None = None
    reason: Text | None = None

    @model_validator(mode="after")
    def check_fill(self) -> Self:
        if self.status == "FILLED":
            if not self.filled_lots or self.fill_paise is None or self.reason:
                raise ValueError("fill requires quantity and price only")
        elif self.filled_lots or self.fill_paise is not None or not self.reason:
            raise ValueError("rejection requires a reason and no fill")
        return self


class Position(Event):
    contract: Contract
    net_lots: Positive | Annotated[int, Field(strict=True, lt=0)]
    average_entry_paise: Positive


class TradeRecord(Event):
    mode: Literal["paper"] = "paper"
    result_id: UUID4
    contract: Contract
    side: Literal["BUY", "SELL"]
    lots: Positive
    fill_paise: Positive
    fees_paise: Nonnegative
    slippage_paise: Annotated[int, Field(strict=True)]

    @model_validator(mode="after")
    def check_time(self) -> Self:
        if self.at >= self.contract.expiry:
            raise ValueError("fill must precede expiry")
        return self
