"""All prices, tokens and packets in these tests are simulated."""

import json
import struct
from contextlib import closing
from datetime import timedelta
from unittest.mock import MagicMock

import pytest

from adapters.angel import Angel, FeedError, decode, master
from python_core.contracts import Contract
from python_core.market import Book, Simulated, utc
from python_core.pipeline import demo, ingest
from python_core.storage import FIELDS, Historical, Store
from research.statements import statement, tradebook

AT = utc("2026-01-01T09:15:00+05:30")
C = Contract(
    index="NIFTY",
    expiry="2026-01-02T10:00:00Z",
    strike_paise=10000,
    kind="CE",
    units_per_lot=5,
)
S = {(2, "42"): C}
T = list(Simulated([C], AT).ticks())


def test_quality():
    b = Book([C], "synthetic")
    assert b.missing(AT) == (C,)
    assert b.accept(T[1], T[1].at)
    assert not b.accept(T[1], T[1].at)
    assert not b.accept(T[0], T[1].at)
    assert not b.accept(T[2], AT)
    late = AT + timedelta(seconds=12)
    assert not b.accept(T[2], late)
    with pytest.raises(ValueError):
        b.chain(late)
    assert b.accept(next(Simulated([C], late).ticks()), late)
    assert b.issues == dict(duplicate=1, out_of_order=1, stale=1, future=1, gap=1)
    assert b.chain(late).at == late


def test_parquet_replay(tmp_path):
    p = tmp_path / "t.parquet"
    with closing(Store(tmp_path / "db")) as s:
        s.write(reversed(T))
        s.write(T)
        delays = []
        assert list(s.replay(2, delays.append)) == T
        assert delays == [0.5, 0.5]
        s.export(p)
    assert list(Historical(p).ticks()) == T


def test_demo(tmp_path, capsys):
    demo(tmp_path)
    for _ in range(2):
        ingest(tmp_path / "simulated.parquet", tmp_path)
    data = list(Historical(tmp_path / "history.parquet").ticks())
    assert len(data) == 12 and {t.source for t in data} == {"synthetic"}
    assert {t.contract.index for t in data} == {"NIFTY", "SENSEX"}
    assert "SIMULATED" in capsys.readouterr().out


def test_csv(tmp_path):
    f = tmp_path / "t.csv"
    line = "2026-01-01T09:15:00+05:30,NIFTY,2026-01-02T10:00:00Z,10000,CE,5,1,2\n"
    f.write_text(",".join(FIELDS) + "\n" + line)
    tick = next(Historical(f).ticks())
    assert tick.at == AT and tick.contract == C and tick.source == "historical"
    f.write_text(",".join(FIELDS) + "\n" + line * 257 + line.replace(",1,2", ",1,"))
    with closing(Store(":memory:")) as s:
        with pytest.raises(ValueError):
            s.write(Historical(f).ticks())
        assert list(s.replay()) == []
    f.write_text("at,close\n1,2")
    with pytest.raises(ValueError):
        list(Historical(f).ticks())


@pytest.mark.parametrize("name,seg,code", [("NIFTY", "NFO", 2), ("SENSEX", "BFO", 4)])
def test_master(tmp_path, name, seg, code):
    p = tmp_path / "m.json"
    row = dict(
        name=name,
        exch_seg=seg,
        token="42",
        expiry="02JAN2026",
        symbol=name + "100CE",
        strike="10000.000000",
        lotsize="5",
        instrumenttype="OPTIDX",
    )
    p.write_text(json.dumps([row, dict(row, instrumenttype="FUTIDX")]))
    c = master(p)[code, "42"]
    assert c.index == name and c.expiry == C.expiry and c.strike_paise == 10000
    p.write_text(json.dumps([row, row]))
    with pytest.raises(ValueError):
        master(p)


def packet():
    p = bytearray(379)
    struct.pack_into("<BB25sqq", p, 0, 3, 2, b"42", 100, int(AT.timestamp() * 1000))
    for offset, flag, price in [(147, 1, 10), (167, 1, 12), (247, 0, 15), (267, 0, 14)]:
        struct.pack_into("<hqqh", p, offset, flag, 5, price, 1)
    return bytes(p)


def test_depth():
    t = decode(packet(), S)
    assert (t.at, t.bid_paise, t.ask_paise, t.source) == (AT, 12, 14, "market")
    assert decode(packet()[:247] + bytes(132), S) is None
    for p in [b"", packet()[:-1], b"\x02" + packet()[1:]]:
        with pytest.raises(ValueError):
            decode(p, S)


def headers():
    return dict.fromkeys(
        ["Authorization", "x-api-key", "x-client-code", "x-feed-token"],
        "private-test-marker",
    )


def connection(*messages):
    ws = MagicMock()
    ws.__enter__.return_value = ws
    ws.recv.side_effect = messages
    return ws


def test_reconnect():
    a = connection(OSError())
    b = connection("pong", packet())
    waits = []
    feed = Angel(S, headers, opener=MagicMock(side_effect=[a, b]), wait=waits.append)
    with closing(feed.ticks()) as stream:
        assert next(stream).bid_paise == 12
    assert waits == [1] and a.send.call_args == b.send.call_args
    assert json.loads(feed.message)["params"] == {
        "mode": 3,
        "tokenList": [{"exchangeType": 2, "tokens": ["42"]}],
    }


@pytest.mark.parametrize(
    "error", [OSError("private-test-marker"), ValueError("private-test-marker")]
)
def test_fail_closed(error, caplog):
    op = MagicMock(side_effect=error)
    with pytest.raises(FeedError) as e:
        next(Angel(S, headers, 1, op, lambda _: None).ticks())
    assert op.call_count == (2 if isinstance(error, OSError) else 1)
    assert (
        e.value.__context__ is None
        and "private-test-marker" not in str(e.value) + caplog.text
    )


def test_tradebook(tmp_path):
    f = tmp_path / "t.csv"
    h = "fill_id,at,contract_code,side,units,price_paise,fees_paise\n"
    a = "a,2026-01-01T00:00:00Z,X,SELL,3,100,2\n"
    b = "b,2026-01-01T01:00:00Z,X,BUY,3,80,3\n"
    f.write_text(h + a)
    assert tradebook(f)["net_paise"] is None
    f.write_text(h + a + b)
    assert tradebook(f)["net_paise"] == 55
    for lines in (a + a, b + a):
        f.write_text(h + lines)
        with pytest.raises(ValueError):
            tradebook(f)


def test_statement(tmp_path):
    f = tmp_path / "p.csv"
    f.write_text("date,gross_paise,fees_paise\n2026-01-02,-30,3\n2026-01-01,100,2\n")
    assert statement(f) == dict(
        days=2, winning_days=1, net_paise=65, max_drawdown_paise=33
    )
    f.write_text("account,date,gross_paise,fees_paise\n")
    with pytest.raises(ValueError):
        statement(f)


def test_heartbeat_timeout(monkeypatch):
    ws = connection("pong", "pong")
    clock = iter([0, 10, 20, 31])
    monkeypatch.setattr("adapters.angel.time", MagicMock(monotonic=lambda: next(clock)))
    with pytest.raises(FeedError, match="exhausted"):
        next(Angel(S, headers, 0, lambda _: ws).ticks())
    assert [c.args[0] for c in ws.send.call_args_list[1:]] == ["ping", "ping"]


def test_local_socket():
    import threading
    from websockets.sync.server import serve
    from websockets.sync.client import connect

    def handler(ws):
        if json.loads(ws.recv())["params"]["mode"] == 3:
            ws.send(packet())

    with serve(handler, "127.0.0.1", 0) as server:
        port = server.socket.getsockname()[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def op(_):
            return connect(f"ws://127.0.0.1:{port}", proxy=None)

        try:
            with closing(Angel(S, headers, 0, op).ticks()) as stream:
                assert next(stream).contract == C
        finally:
            server.shutdown()
            thread.join(timeout=3)


def test_feed_error_no_echo():
    ws = connection("private-test-marker")
    with pytest.raises(FeedError) as e:
        next(Angel(S, headers, 0, lambda _: ws).ticks())
    assert "private-test-marker" not in str(e.value)
