"""Angel One SmartAPI v2 market feed only. No SDK login or trading endpoints."""

import json
import logging
import socket
import struct
import time
from collections import Counter
from datetime import UTC, datetime
from datetime import time as wall_time
from decimal import Decimal
from pathlib import Path

from websockets.exceptions import ConnectionClosed, InvalidStatus, WebSocketException
from websockets.sync.client import connect

from python_core.contracts import Contract, OptionTick
from python_core.market import IST

HOST = "smartapisocket.angelone.in"
SEGMENTS = {"NIFTY": ("NFO", 2), "SENSEX": ("BFO", 4)}


def master(path, cutoff=wall_time(15, 30)):
    result = {}
    for row in json.loads(Path(path).read_bytes()):
        name = row.get("name")
        if name not in SEGMENTS or row.get("instrumenttype") != "OPTIDX":
            continue
        segment, code = SEGMENTS[name]
        token = row["token"]
        if (
            row["exch_seg"] != segment
            or not token.isascii()
            or not token.isdigit()
            or (code, token) in result
        ):
            raise ValueError("unexpected segment or duplicate/invalid token")
        strike = Decimal(row["strike"])
        if not strike.is_finite() or strike != int(strike):
            raise ValueError("invalid strike")
        day = datetime.strptime(row["expiry"], "%d%b%Y").date()
        result[code, token] = Contract(
            index=name,
            kind=row["symbol"][-2:],
            expiry=datetime.combine(day, cutoff, IST),
            strike_paise=int(strike),
            units_per_lot=int(row["lotsize"]),
        )
    if not result:
        raise ValueError("no supported instruments")
    return result


def decode(packet, selected):
    if not isinstance(packet, bytes) or len(packet) != 379 or packet[0] != 3:
        raise ValueError("expected SNAP_QUOTE")
    key = (packet[1], packet[2:27].split(b"\0")[0].decode("ascii").strip())
    if key not in selected:
        raise ValueError("unsubscribed instrument")
    ms = struct.unpack_from("<q", packet, 35)[0]
    levels = {0: [], 1: []}
    for side, size, price, _ in struct.iter_unpack("<hqqh", packet[147:347]):
        if side not in levels or size < 0 or price < 0:
            raise ValueError("invalid level")
        if size and price:
            levels[side].append(price)
    if not all(levels.values()):
        return None
    return OptionTick(
        contract=selected[key],
        at=datetime.fromtimestamp(ms / 1000, UTC),
        bid_paise=max(levels[1]),
        ask_paise=min(levels[0]),
        source="market",
    )


def dial(headers):
    # Preconnected socket prevents cross-host redirects. TLS uses the URI hostname.
    quiet = logging.Logger("private-feed")
    quiet.disabled = True
    sock = socket.create_connection((HOST, 443), timeout=10)
    try:
        return connect(
            "wss://" + HOST + "/smart-stream",
            sock=sock,
            proxy=None,
            additional_headers=headers,
            logger=quiet,
            open_timeout=10,
            close_timeout=3,
            max_size=65536,
        )
    except BaseException:
        sock.close()
        raise


class FeedError(RuntimeError):
    pass


class Angel:
    def __init__(self, selected, credentials, retries=3, opener=dial, wait=time.sleep):
        self.selected = dict(selected)
        if not 1 <= len(selected) <= 50 or retries < 0:
            raise ValueError("invalid subscription or retry budget")
        groups = {}
        for (code, token), contract in selected.items():
            if (
                code != SEGMENTS[contract.index][1]
                or not token.isascii()
                or not token.isdigit()
            ):
                raise ValueError("invalid subscription")
            groups.setdefault(code, []).append(token)
        self.message = json.dumps(
            {
                "correlationID": "qephase001",
                "action": 1,
                "params": {
                    "mode": 3,
                    "tokenList": [
                        {"exchangeType": k, "tokens": v} for k, v in groups.items()
                    ],
                },
            }
        )
        self.credentials, self.retries, self.opener, self.wait = (
            credentials,
            retries,
            opener,
            wait,
        )
        self.issues = Counter()

    def ticks(self):
        headers = None
        for attempt in range(self.retries + 1):
            fatal = False
            try:
                if headers is None:
                    headers = self.credentials()
                if set(headers) != {
                    "Authorization",
                    "x-api-key",
                    "x-client-code",
                    "x-feed-token",
                } or not all(
                    isinstance(v, str) and v.isascii() and v.isprintable() and v.strip()
                    for v in headers.values()
                ):
                    raise FeedError()
                with self.opener(headers) as ws:
                    ws.send(self.message)
                    last = last_ping = time.monotonic()
                    while True:
                        now = time.monotonic()
                        if now - last > 30:
                            raise TimeoutError()
                        if now - last_ping >= 10:
                            ws.send("ping")
                            last_ping = now
                        try:
                            packet = ws.recv(timeout=1)
                        except TimeoutError:
                            continue
                        if packet in ("pong", b"pong"):
                            continue
                        if isinstance(packet, str):
                            raise FeedError()
                        tick = decode(packet, self.selected)
                        if tick is None:
                            self.issues["missing_depth"] += 1
                        else:
                            last = time.monotonic()
                            yield tick
            except InvalidStatus as exc:
                fatal = exc.response.status_code < 500
            except (OSError, ConnectionClosed, WebSocketException):
                pass
            except Exception:
                fatal = True
            # Raise outside the handler so remote error text cannot leak via chaining.
            if fatal:
                raise FeedError("feed rejected or invalid packet")
            if attempt == self.retries:
                raise FeedError("connection retry budget exhausted")
            self.issues["reconnect"] += 1
            self.wait(min(2**attempt, 16))
