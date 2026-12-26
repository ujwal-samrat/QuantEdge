"""Synthetic fixtures only. No exchange specifications are implied."""
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

import _quantedge
from python_core import contracts as q

AT = "2026-01-01T10:00:00+05:30"
C = dict(index="NIFTY", expiry="2026-01-02T10:00:00Z", strike_paise=100,
         kind="CE", units_per_lot=10)
T = dict(at=AT, contract=C, source="synthetic", bid_paise=2, ask_paise=3)
I = dict(at=AT, contract=C, side="BUY", lots=1, limit_paise=3)
O = dict(**I, recommendation_id=uuid4(), risk_verdict_id=uuid4(), human_approval_id=uuid4())
R = dict(at=AT, order_id=uuid4(), status="FILLED", filled_lots=1, fill_paise=3)


def test_structure():
    root = Path(__file__).resolve().parents[1]
    for path in ("docs cpp_engine/include cpp_engine/src cpp_engine/bindings cpp_engine/tests "
                 "python_core research adapters dashboard data tests config").split():
        assert (root / path).is_dir()
    for path in ("README.md docs/SPEC.md docs/ARCHITECTURE.md docs/MATHEMATICS.md "
                 ".gitignore .env.example pyproject.toml CMakeLists.txt").split():
        assert (root / path).stat().st_size


def test_native():
    for n in (0, 1, 13, 2**32 - 1):
        assert _quantedge.bit_count(n) == n.bit_count()
    with pytest.raises(TypeError):
        _quantedge.bit_count(-1)


def test_roundtrip():
    tick = q.OptionTick(**T)
    assert tick.at.hour == 4 and tick.at.minute == 30
    assert tick.id != q.OptionTick(**T).id
    chain = q.OptionChain(at=AT, ticks=[tick])
    rec = q.TradeRecommendation(**I, chain_id=chain.id, rationale="fixture",
                                estimated_cost_paise=1, estimated_slippage_paise=0,
                                uncertainty="unknown")
    verdict = q.RiskVerdict(at=AT, recommendation_id=rec.id, decision="ALLOW", reason="fixture")
    order = q.OrderRequest(**I, recommendation_id=rec.id, risk_verdict_id=verdict.id,
                           human_approval_id=uuid4())
    assert order.mode == "paper"
    result = q.OrderResult(**(R | dict(order_id=order.id)))
    pos = q.Position(at=AT, contract=C, net_lots=-1, average_entry_paise=3)
    trade = q.TradeRecord(at=AT, result_id=result.id, contract=C, side="BUY",
                          lots=1, fill_paise=3, fees_paise=0, slippage_paise=-1)
    rejected = q.OrderResult(at=AT, order_id=uuid4(), status="REJECTED",
                             filled_lots=0, reason="fixture")
    for event in (tick, chain, rec, verdict, order, result, pos, trade, rejected):
        assert type(event).model_validate_json(event.model_dump_json()) == event


@pytest.mark.parametrize("change", [
    dict(at=0), dict(at=AT[:19]), dict(at=C["expiry"]), dict(id="bad"),
    dict(bid_paise=4), dict(ask_paise=2.5), dict(bid_paise=True),
    dict(contract=C | dict(units_per_lot=0)), dict(extra=1),
])
def test_bad_tick(change):
    with pytest.raises(ValidationError):
        q.OptionTick(**(T | change))


@pytest.mark.parametrize("ticks", [
    [], [T, T], [T, T | dict(contract=C | dict(index="SENSEX", kind="PE"))],
    [T | dict(at="2026-01-01T11:00:00+05:30")],
])
def test_bad_chain(ticks):
    with pytest.raises(ValidationError):
        q.OptionChain(at=AT, ticks=ticks)


@pytest.mark.parametrize("change", [
    dict(mode="live"), dict(lots=0), dict(human_approval_id=None),
    dict(risk_verdict_id=O["recommendation_id"]), dict(limit_paise=-1),
])
def test_bad_order(change):
    with pytest.raises(ValidationError):
        q.OrderRequest(**(O | change))


@pytest.mark.parametrize("change", [dict(status="REJECTED"), dict(filled_lots=0),
                                    dict(fill_paise=None), dict(mode="live")])
def test_bad_result(change):
    with pytest.raises(ValidationError):
        q.OrderResult(**(R | change))
