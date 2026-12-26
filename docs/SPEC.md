# Phase 0 contract specification
All eight events are frozen Pydantic models. Unknown fields fail validation. Each
event gets a UUIDv4 unless replay supplies one. A future store must enforce global
uniqueness and replay idempotency. Use model_validate_json for untrusted JSON.
Times (at and expiry) require an aware datetime or ISO timestamp with T and offset,
normalized to UTC. Numeric epochs are rejected to avoid seconds/milliseconds ambiguity.

Contract identifies index (NIFTY or SENSEX), expiry instant, positive strike in
paise, CE or PE, and positive units per lot. Obtain expiry and lot size from verified
instrument metadata in future phases. Money and lot counts use strict integers.

| Event | Meaning and constraints |
|---|---|
| OptionTick | One pre-expiry quote per unit. 0 ≤ bid ≤ ask and ask > 0. Explicit synthetic, historical or market source. |
| OptionChain | Nonempty snapshot of one index, expiry, lot size and source. Unique strike/type pairs and tick IDs. Tick time ≤ snapshot time < expiry. |
| TradeRecommendation | Pre-expiry BUY or SELL with positive lots and per-unit limit, chain ID, rationale, uncertainty and nonnegative estimated total costs and slippage. |
| RiskVerdict | ALLOW or DENY with recommendation ID and nonblank reason. |
| OrderRequest | Paper limit intent with distinct recommendation, verdict and human approval references. |
| OrderResult | Paper outcome linked to order. FILLED requires positive lots and per-unit price. REJECTED requires zero lots, no price and a reason. Partial fills deferred. |
| Position | Open signed net lots (positive long, negative short) and positive average entry price per unit. Zero lots closes a position. |
| TradeRecord | Single paper fill linked to result, with side, positive lots and per-unit fill, nonnegative total fees and signed total slippage. |

Source labels are declarations. Tests use synthetic inputs exclusively. Validation
does not verify market provenance, liquidity, approval authenticity, related event
contents, current exchange rules or quote freshness. There is no execution API.

## Phase 1
The [data guide](DATA.md) defines ingestion, replay, provenance and data-quality
policies. Storage deduplicates identical quote observations within a database.
The feed uses a stricter two-sided book requirement than the general OptionTick schema.

## Phase 2
See [mathematics and API](MATHEMATICS.md) for domain limits, conventions and
accuracy. This is a stand-alone library. Model values use floating point.
Accounting contracts continue to require integer paise. Market timestamps,
time conventions, dividends and volatility inputs must be supplied explicitly.
The engine never converts model outputs into executable prices or signals.
