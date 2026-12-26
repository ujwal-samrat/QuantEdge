# Phase 1 data guide
Use PowerShell from the project root after README setup. All example values are simulated.
Keep private inputs in data/ on a secure local machine. Git ignores this directory
except its placeholder. Files are unencrypted. Do not upload account reports or secrets.

## Quote files and replay
CSV (UTF-8) or flat Parquet use these exact fields. The last two columns source and
id are optional (omit entirely). If present, id must be a UUIDv4. Only omit source
for real historical records. Keep synthetic labels on simulated inputs.

```csv
at,index,expiry,strike_paise,kind,units_per_lot,bid_paise,ask_paise,source
2026-01-01T09:15:00+05:30,NIFTY,2026-01-02T15:30:00+05:30,2000000,CE,10,1000,1010,synthetic
```

Prices and strikes are integer paise. Timestamps require offsets or aware Parquet
timestamps and normalize to UTC. Labels are declarations, not proof of origin.
Use chronological input per instrument. The importer rejects malformed rows atomically.
Use trusted local paths and separate projects or databases for unrelated datasets.

```powershell
& $py -m python_core.pipeline import data/quotes.csv
& $py -m python_core.pipeline import data/quotes.parquet
& $py -m python_core.pipeline replay history --speed 0
```

Each import appends to history.duckdb and refreshes history.parquet. Identical
contract/source/time/bid/ask observations collapse even with different IDs. This
is quote-state history, not an exact message tape. Replay orders by event time,
then insertion order. Zero runs immediately, 1 uses original intervals, 10 runs
at tenfold speed including overnight gaps. Replay preserves source and UUID.
DuckDB uses two threads and a 384 MB engine memory target. Budget extra memory
for Python, master JSON and temporary disk space for sorting.

Book accepts one index, expiry, lot size and source at a time. It requires all
expected contracts to be fresh for chain(now). Inspect missing(now) for absent,
expired or stale members. Live time uses UTC wall time, so synchronize the PC clock.
The default age is five seconds. Historical validation uses event time, never
today's date. Repeated latest quotes, earlier timestamps and future or stale
ticks are dropped and counted. Different prices at equal timestamps are allowed.
Gaps over five seconds are warnings only. File checks reset per import. Historical
files cannot reveal contracts absent from the entire file without an expected
universe. A quiet market, overnight break or reconnect can also cause gaps.
There is no guaranteed packet-loss detection, backfill or exchange calendar.

## Authorized market feed only
Only run capture with account-holder permission, an authorized SmartAPI session
and the relevant exchange data permissions. Check your current terms for local
storage and replay. This adapter sends subscription and heartbeat messages only.
It cannot restrict the privileges of an existing account token. Use minimum
permissions. Never enter secrets in chat, URLs, command arguments or config files.

1. Obtain fresh session values through Angel One's authorized login flow outside
   QuantEdge. No password, PIN, TOTP or refresh token belongs in this project.
2. Download the current public instrument file and list matching contracts.

```powershell
New-Item -ItemType Directory -Force data | Out-Null
Invoke-WebRequest -Uri 'https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json' -OutFile data/master.json
& $py -c "from adapters.angel import master; print(*[(f'{s}:{t}',c) for (s,t),c in master('data/master.json').items()],sep='\n')" | Out-File data/instruments.txt
notepad data/instruments.txt
```

3. Check index, expiry, strike, option type and lot size against the broker.
   Choose one contract for the first check. NFO uses 2 and BFO uses 4.
   Enter the segment and current token as displayed. Never reuse stale token maps.
   The master provides dates only. The configurable 15:30 Asia/Kolkata cutoff is
   a regular-session assumption. Skip exceptional sessions unless independently
   verified and overridden via master(path, cutoff). Use up to 50 keys from one
   series per capture (a local limit). Run during an active session.

```powershell
$key = Read-Host 'Enter segment:token from the current list'
& $py -m python_core.pipeline capture data/master.json $key --limit 10
& $py -m python_core.pipeline replay market
```

4. At hidden prompts supply the WebSocket Authorization JWT, API key, client
   code and feed token in that order. Compare captured prices and UTC times to
   the broker terminal before relying on the adapter. Stop with Ctrl+C.
   Each accepted quote commits to market.duckdb. Limit counts decoded quotes
   before freshness filtering. This lightweight recorder targets small subscriptions.
   No auto-login. Restart with a fresh session if rejected.

The v2 TLS socket requests mode 3. Only 379-byte packets from subscribed tokens
are decoded. Exchange epoch milliseconds convert to UTC. Among populated levels
use the highest buy and lowest sell in paise. Incomplete depth is counted and
skipped. Invalid payloads stop capture. Heartbeats run every ten seconds during
consumption. Thirty seconds without a usable quote triggers reconnect. Three
transport retries per run sleep 1, 2 and 4 seconds and resubscribe. Failures
are sanitized. Do not enable network traces, debug dumps or logging of locals.

## Anonymized statement analysis
Map your local export to these exact CSV headers first. Remove names, client and
account numbers, order IDs and notes. Use opaque unique fill aliases and a stable
contract alias per full instrument including expiry, strike and CE/PE. No original
broker statement layout was supplied. This importer accepts normalized CSV only.

```csv
fill_id,at,contract_code,side,units,price_paise,fees_paise
f1,2026-01-01T09:30:00+05:30,c1,BUY,10,1000,5
f2,2026-01-01T09:31:00+05:30,c1,SELL,10,1010,5
```

```csv
date,gross_paise,fees_paise
2026-01-01,100,10
```

```powershell
& $py -m research.statements tradebook data/fills.csv
& $py -m research.statements statement data/daily.csv
```

Provide chronological fills starting flat, units rather than lots, actual execution
prices and total charges per fill. Include settlement closures where applicable.
Open quantities suppress net P&L. A missing opening balance cannot be inferred.
Daily gross must exclude charges, one row per date. Do not subtract charges twice.
Compare totals over identical closed periods. Never add both reports together.
See MATHEMATICS.md. No return forecasts or trading recommendations are produced.

## Provider evidence and limits
Checked 26 December 2026. The public master parsed 1,858 NIFTY and 3,812 SENSEX
OPTIDX rows in one snapshot. Counts and lot sizes change. No authenticated data
was accessed. Live entitlement, latency, actual depth, timestamp quality and
session acceptance are unverified. Simulated protocol tests exercise local logic.

- [SmartAPI streaming specification](https://smartapi.angelone.in/docs/MarketData)
  and [official SDK](https://github.com/angel-one/smartapi-python), inspected
  smartapi-python 1.5.5 for exchange codes and binary layout.
- [Historical API](https://smartapi.angelone.in/docs/Historical) documents OHLCV
  candles. Neither candles nor last prices reconstruct bid/ask ticks.
- [Angel One moderator response](https://smartapi.angelone.in/smartapi/forum/topic/4012/release-note-free-historical-data-access-for-indices-nse-nfo-bse-bfo-mcx-and-cds-with-smartapi)
  reports no expired F&O history at that time. Current expired coverage is
  unconfirmed. The public master is not a historical archive.
- Use licensed historical bid/ask data with point-in-time contract metadata or
  permitted forward recordings. Keep OHLCV separate for candle research. Personal
  fills describe executions only. No missing quote is inferred from them.
