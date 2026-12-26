# QuantEdge | Phases 0–2 audit and development plan

26 December 2026 · Baseline 0.2.0 · Planning only · No broker session used

**Decision.** Retain the contracts, adapters, storage, accounting and numerical library. Prioritize replay fidelity, synchronized underlying and option data, and precisely defined outcomes before evaluating a predictive model. There is enough infrastructure for offline method development. There is no evidence yet of calibrated forecasts, executable historical returns or a personal trading edge.

**Release boundary.** Everything marked proposed below remains unimplemented. No Phase 2A work is authorized by this document. All execution remains disabled. A paper-only schema is the current limit. No runtime generative AI, independent broker access by strategies or broker access from C++.

## 1. Evidence and existing functionality

All 37 baseline files matched the saved Phase 2 archive byte for byte. The repository had no Git commits at inspection. Use archive SHA-256 `25f9f23e3ed8afad92356f7869c5d6b6ea30ba820c6329418f0fd75a59c1cc9c` as the baseline identity. Preserve a versioned baseline before future implementation.

| Area inspected | Working behavior to retain | Boundary |
|---|---|---|
| README, CMake, pyproject, environment template, Git exclusions | Python 3.12, C++20, pybind11, local build and tests, ignored data folder | Build and install separate. Version ranges alone do not reproduce a research run. Ignoring data does not encrypt it. |
| python_core/contracts.py | Frozen Pydantic events, UUIDs, UTC times, integer paise, lots, quotes, chain, recommendation, verdict, request, result, position and trade records | Schema validation only. No persistent authority, portfolio ledger, approval store or risk engine. |
| adapters/angel.py and python_core/market.py | Master parsing, mode 3 best bid/ask, heartbeat, retry and resubscription, provider interface, simulated series and freshness checks | Single-series book. Transport tests use local or synthetic inputs. |
| python_core/pipeline.py and storage.py | Demo, bounded capture, strict CSV/Parquet quote import, transactional DuckDB writes and timed replay | Quote-state history. No synchronized research event log. |
| research/statements.py | Anonymized CSV, FIFO realized matching, fees, open quantities, daily net and drawdown | Descriptive aggregates. No personal records supplied. |
| cpp_engine/include, src, bindings | Stable moments, returns, covariance, correlation, rolling windows, normal functions, European BSM, Greeks, safeguarded IV, GBM paths, discounted MC | Synchronous library. No fitted predictive model or live scheduling. |
| tests, cpp_engine/tests, research/benchmark.py, docs | Reference formulas, finite differences, parity, independent draws, file and transport fixtures, timings, mathematical conventions | No historical calibration tests. Dashboard and config remain placeholders. |

**Inventory check.** Each local database, history.duckdb and simulated.duckdb, contained 12 synthetic rows only. They are not two independent samples. No usable historical market panel or personal ledger was found in the project. The earlier instrument count is a dated metadata snapshot, not price coverage.

## 2. Phase 0 gaps and proposed event contracts

Extend by composition. Preserve existing serialized events, integer execution units and validation. Add a versioned envelope with event ID, schema version, source, dataset/run ID, event time, receipt time, availability time, parent IDs and data-quality flags. Represent unavailable fields explicitly. Store UTC and derive local session keys via Asia/Kolkata. Every downstream calculation must identify its decision cutoff. Never read a parent available after that cutoff.

| Proposed record | Essential fields and acceptance rule |
|---|---|
| InstrumentVersion, Session | Venue, segment, effective dates, token, canonical contract, tick and lot sizes, authoritative expiry instant, calendar version and open intervals. Reject ambiguous lookups. |
| MarketObservation, Candle, SnapshotManifest | Underlying or option identifier, source sequence when supplied, local receive order, price basis, sizes, OI, volume, bar interval and finality, expected/observed members, skew and freshness. Link legacy ticks and chains by ID. |
| RegimeState | As-of time, lookback, classifier version, trend and volatility state, probabilities or unknown, expiry and weekday tags. Validate normalized weights per axis. |
| ForecastDistribution | Instrument, target variable, horizon, units, measure P/Q/scenario, training cutoff, model and calibration IDs, ordered quantiles, interval level, support and abstention reason. Reject crossed quantiles and unvalidated P outputs in research decisions. |
| SimulationRun, BarrierOutcome | Dynamics, seed and generator, grid, parameter version, path count, barrier basis, direction, horizon, hits by cause, censored/ambiguous counts, error bounds. Counts must reconcile to the denominator. Separate observed outcomes from simulated estimates. |
| HistoricalTradeContext | Opaque episode and fill IDs, mapped contract version, side, quantity, opening balance, fees, entry snapshot, regime, coverage and missingness. Keep future path statistics and actual exits in a separate label record. |
| StrategyCandidate | Versioned rule, hypothesis, forecast and snapshot IDs, proposed terms, expiry, fill assumptions, expected cost range and abstention reason. Only eligible candidates can become existing recommendations. |
| ModelValidation | Data fingerprint, code/build ID, folds and exclusions, frozen parameters, benchmark scores, calibration, subgroup support, uncertainty, validity period and review status. Reject stale or mismatched approvals of a model. |
| HumanApproval | Authenticated actor alias, exact immutable terms and recommendation revision, verdict and snapshot IDs, decision time, expiry, revocation and single-use status. Any changed terms invalidate approval. |
| PaperOrderEvent, Fill | Requested, acknowledged, partial, filled, cancelled, rejected, expired and uncertain states. Unique fill IDs, remaining quantity and reconciled costs. Map terminal outcomes to legacy records only when representable. |

## 3. Architectural weaknesses and reproduced failure modes

**Priority 1 · Replay can change the ending quote.** In an in-memory synthetic test, three same-time bids of 100, 101 and 100 paise with asks two paise higher were all accepted by Book. Store replay returned 100 and 101. The composite uniqueness key discards the final return to the initial state. Export also drops seq. A time stamp and a price pair cannot uniquely identify a market event. This can distort later fills and barrier ordering.

Proposed repair: retain quotes as a compatibility view. Journal events under stable provider identities where trustworthy, otherwise session/connection epoch plus local receive sequence. Identify retries separately from genuine returns to a prior quote. Preserve sequence in Parquet and retain late arrivals and rejection reasons. Reproduce availability order for research, with a separate event-time view for aggregation. Mark uncertain exchange ordering explicitly. Historical rows lost earlier cannot be recovered by migration.

**Priority 1 · Capture and analysis compete.** The CLI defaults to ten decoded ticks. It writes each accepted quote in a transaction that queries max(seq). A synchronous consumer can delay the next heartbeat. The feed-level timeout can miss one silent token while others update. The native bindings hold the GIL. Use one lightweight reader, a bounded buffer and a durable micro-batch writer. Measure queue depth, dropped events, per-token age, clock skew, persistence and forecast latency. On overflow, flag loss, invalidate affected snapshots and pause analysis. Never silently skip gaps. Benchmark before adding worker processes.

**Priority 1 · Time and provenance.** A historical record can declare market origin, while collect selects a clock using that label. Separate capture/replay mode from provenance. Inject the clock explicitly. Historical import checks order within each invocation only. Missing source defaults to historical. Require a source manifest for research, isolate test data and prevent synthetic promotion. Frozen UUID references in requests do not verify authority.

**Priority 2 · Decision integrity.** There is no risk coordinator, restart-safe idempotency, partial-fill reconciliation, kill switch or human approval service. An unknown order state must freeze new exposure until reconciled. A future protective action needs an explicitly approved policy for disconnections and delayed human responses. No such authority exists today.

## 4. Phase 1 coverage and actual data dependencies

| Capability | Current limitation | Required extension |
|---|---|---|
| NIFTY and SENSEX streaming | Both option segments understood. Local cap of 50 keys per Angel instance. CLI Book requires one index, expiry and lot size. No dedicated underlying feed. | Synchronize verified index observations and option books. Route by venue and series, manage dynamic subscriptions and expiry rollover, enforce actual account quotas. Keep capture read-only. |
| Quotes and OI | Decoder retains best prices only. Drops quantities, deeper levels, volume, OI and event sequence. One-sided books skipped. | Preserve available raw fields with units and missing-side indicators. Validate freshness and nonnegative quantities. Compute OI changes from trustworthy levels. Never treat OI as traded volume. |
| Chain snapshots | In-memory all-members-fresh check, default five seconds. No stored universe or snapshot lineage. | Persist as-of membership, underlying reference, age distribution and maximum skew. Permit flagged partial displays. Reject incomplete required legs for research decisions. |
| Multi-timeframe candles | No trade candle feed or aggregator. A quote midpoint is not a trade. | Build session-anchored [start,end) bars, initially 1, 5 and 15 minutes. Separate index, trade and midpoint series. Aggregate O/H/L/C from eligible observations, volume from verified trades or reset-aware daily counter differences. Use last valid OI. Keep empty bars missing. |
| Session and expiry | UTC validation and IST master date plus configurable 15:30 assumption only. | Version venue calendars, holidays, exceptional sessions, early closures, expiry revisions, contract mappings and effective lot changes. Never infer expiry from weekday alone. |
| Historical import | Existing CSV/Parquet reader requires two-sided quotes. No historical REST importer, candle archive or point-in-time symbol master. | Separate candle/OI adapters and quote schema. Partition by venue, session and series, preserve original files, source rights, checksums and coverage inventory. |
| Recording | Retry and heartbeat exist. No session lifecycle, persistent gap log, refresh coordination, process recovery or continuous supervision. | Explicit authorized start, subscription confirmation, validity checks, bounded retries, restart checkpoint, end-of-session flush and reconciliation. Stop on invalid authorization. |
| Personal exports | Normalized chronological fills starting flat and daily totals only. | Preserve current importer, add local format mappings and per-episode results. Handle carry-in inventory, settlement, reversals, strategy legs and fee allocation before attribution. |

**Availability review, 26 December 2026.** [SmartAPI market-data documentation](https://smartapi.angelone.in/docs/MarketData) describes OHLCV candles and historical OI for live F&O contracts. The [streaming response specification](https://smartapi.angelone.in/docs/Instruments) lists OI and depth and flags the OI-change percentage as unusable. An [earlier Angel One support reply](https://smartapi.angelone.in/smartapi/forum/topic/4012/release-note-free-historical-data-access-for-indices-nse-nfo-bse-bfo-mcx-and-cds-with-smartapi) reported no expired F&O history at that time. These documents do not verify current account entitlements, retention, BFO completeness or expired tick coverage. No authenticated request was made.

Before acquiring data, record permitted use, retention and cost. Probe authorized samples for both venues, active and expired contracts, granularities, date boundaries, time zones, pagination, gaps and OI cadence. Compare with the terminal. Seek licensed historical quotes and dated masters or collect permitted observations prospectively. Candles can support coarse movement research. They cannot establish spreads, fill sequence or the order of two barriers inside one bar. Report coverage per task and decline unsupported metrics.

### Personal 6–12 month research protocol

1. With permission, normalize locally and strip personal identifiers, broker order numbers and free text. Keep any alias mapping outside the repository with restricted access. Record coverage dates, time zone, fee basis and opening holdings.
2. Reconcile units, costs and settlement to statements. Require exact paise reconciliation or a documented, reviewed rounding bridge. Never add statement and tradebook totals. Quarantine unresolved periods. Daily totals alone support daily analysis only.
3. Reconstruct position episodes, scale-ins, exits and reversals. Preserve leg ambiguity. FIFO fragments are not strategy wins. Attach only information available at entry. Do not infer intent, stop levels or reasons for exit from fills alone.
4. Separately label net outcomes, maximum adverse/favorable excursion, post-exit recovery at fixed horizons, time in position and slippage where executable quotes exist. Compare alternative exits at matched risk budgets. Report both avoided losses and missed upside.
5. Compare with matched eligible opportunities, including declined or untraded windows when available. Stratify by index, direction, size, time, spread, days to expiry, weekday and regime. Shrink sparse estimates toward pooled rates. Reserve later sessions for evaluation. Selected past fills alone cannot identify the effect of a different strategy.

## 5. Phase 2 mathematical gaps

**Pricing measure Q.** mc_price uses drift r−q, terminal GBM and discounted European payoffs. It estimates a model price. BSM sensitivities, implied volatility and Q exercise probabilities do not measure a trader's chance of profit.

**Physical measure P.** gbm_paths accepts a user-specified drift. Until estimated and validated it generates scenarios only. A P forecast needs a conditional distribution of future returns given information available at decision time. A premium forecast additionally needs joint spot and IV changes, time decay, rates, changing liquidity, expiry settlement and a bid/ask model. A possible design is P scenarios for future states and Q pricing within each state. Calibrate the resulting executable premium outcomes separately. Repricing at constant IV is a sensitivity baseline.

**Diagnostic.** On this build, a synthetic one-year call with S=100, K=200, r=q=0 and σ=0.16 had closed-form value about 0.00003515. With 1,000 draws and seed 42 the estimator reported zero price, zero standard error and [0,0]. This is a finite-sample limitation already anticipated by the mathematics guide. Flag sparse tails and report event counts. Do not infer certainty from zero sampled events.

### Required methods and promotion tests

All rows are proposed. Python owns research specifications, fitting, feature cutoffs and independent references. Prefer the simplest baseline that meets the evaluation criteria.

| Method | Missing capability and proposed approach | Required evidence before use |
|---|---|---|
| Conditional Monte Carlo | Condition initial state and future transitions on as-of features. Draw thousands of paths in batches, accumulate summaries and retain a small diagnostic subset. Distinguish state conditioning from analytic conditioning for variance reduction. | Recover GBM limiting moments. Check multiple independent seeds, stability across grids and path budgets, memory, runtime and predictive calibration. |
| EWMA | Update variance with λ times prior variance plus (1−λ) times prior squared innovation. Fit decay to training sessions, handle warm-up and overnight resets explicitly. | Compare one-step recursion to a manual series. Check no look-ahead, units, floor and volatility loss against rolling variance. |
| GARCH(1,1) | Estimate ω + αε² + βh using lagged residual and variance. Positive intercept, nonnegative coefficients, α+β below one for stationary baseline. Test heavier-tailed innovations only if justified. | Recover synthetic parameters within sampling uncertainty, validate multi-step variance, residual dependence, convergence and fallback to EWMA. |
| Historical block bootstrap | Resample aligned contiguous blocks of returns, volatility and spread changes. Condition on session segment when supported. Select block length in training. | Preserve joint observations and short-lag dependence. No future donors or accidental overnight crossings. Report sensitivity to block lengths and missing stress regimes. |
| First passage | Track first touch, observation time, executable fill and timeout separately. Stream counters and terminate completed paths early. | Hand-labelled path tests, ties, grid refinement and comparison with continuous diffusion results where applicable. Brownian bridge corrections require compatible continuous dynamics. |
| Mean reversion | Test exact Ornstein–Uhlenbeck transition on a demonstrably stationary residual or spread. Estimate half-life and reject unstable fits. | Compare conditional moments and zero-speed limit. Reject unsupported reversion in trending levels and negative price mappings. |
| Jump diffusion | Add Poisson jump counts and calibrated log jumps with explicit mean compensation for the chosen measure. Keep sparse shocks as stress scenarios. | Zero intensity recovers diffusion, jump count and moment tests, gap and tail sensitivity. Avoid counting the same jump variance twice. |
| Bayesian updating | For independent resolved binary events start with Beta(a+w,b+l). Use a multinomial model for target, stop and timeout. Pool sparse groups and account for overlapping observations. | Test prior-only and update arithmetic, delayed labels, prior sensitivity, effective support and held-out reliability. Never count simulated draws as observed trades. |
| Numerical optimization | SciPy bounded estimation, constrained likelihood and multi-start diagnostics. Tune only inside training folds. Keep existing specialized IV solver. | Known optima, infeasible boundaries, gradients, convergence status and deterministic fallback. Record all model and parameter trials. |
| VaR and Expected Shortfall | Model positive portfolio losses after repricing and costs. VaR is the α quantile. ES averages the worst 1−α probability mass with fractional treatment of ties. Specify horizon and confidence. | Hand examples with ties, dependence and sign conventions. Backtest exceedance frequency, clustering and tail severity. Add independent gap and illiquidity stress tests. |
| Forecast uncertainty | Separate path sampling error, fitted parameter uncertainty, predictive dispersion and regime/model uncertainty. Use day-block refits, probability intervals and out-of-sample interval coverage. | Test empirical coverage and width by horizon and group. Report effective sample counts. Abstain under drift, severe extrapolation or inadequate independent sessions. |

### Precisely define target before stop

For a proposed long option, simulate entry using the ask after decision latency. For exits evaluate available bids after applicable trigger and order latency. Reverse sides for shorts. Define whether thresholds are premium, underlying or net P&L, and whether triggers use last trade or quotes. Freeze the chosen convention per experiment. A touch, submitted exit and completed fill are distinct events.

Example hypothesis only: after an observed premium of ₹115, does the executable bid reach ₹130 before falling to ₹105 within 15 minutes? For a past purchase at ₹120 this is a conditional recovery study. If the earlier position was already closed, re-entry is a separate decision with new costs. A rise to ₹170 discovered afterward cannot select the study sample.

For complete paths, estimate P(target first by H), P(stop first by H) and P(neither by H). The three sum to one. Retain both-hit ambiguous bars and missing paths separately. Report bounds treating ambiguous outcomes both ways, or a justified censoring model. Never label missing data as a timeout. Exclude or explicitly model session close and expiry. Report signed P&L distributions for each outcome including gaps, nonfills, remaining positions, spreads, fees and slippage. A high hit rate alone does not establish positive expectancy.

## 6. C++ versus Python and measured performance

Audit rerun of research/benchmark.py on Linux x86-64, Python 3.12.16, NumPy 2.5.5 and SciPy 1.18.1. Median milliseconds per call across seven groups of five. See BENCHMARKS.md for the original run. Synthetic timings include output allocation. The rolling reference uses a different algorithm. No Windows latency claim.

| Workload | C++ | NumPy/SciPy | Placement decision |
|---|---:|---:|---|
| Variance 100k | 0.357 | 0.181 | Keep native API, NumPy for exploratory arrays |
| Log returns 100k | 0.953 | 0.164 | NumPy reference, preserve native near-zero safeguards |
| Rolling 100k, window 32 | 1.129 | 17.391 | Reuse native linear-time aggregations |
| BSM 50 strikes | 0.00478 | 0.00802 | Reuse native batch in small chains |
| BSM 100k | 5.692 | 2.781 | Compare vectorized SciPy for research grids |
| GBM 4,096 × 64 | 11.010 | 6.826 | Keep both reference and existing native path API |
| MC call 100k | 5.173 | 2.495 | Native for bounded memory, NumPy for vector research |

**Python first.** Acquisition, clocks, data validation, calendar, episodes, regime rules, fit and optimization, bootstrap scheduling, calibration, risk policy, dashboard and reporting. SciPy is currently a dev dependency. Declare a research dependency set before relying on it at runtime.

**Native candidates after profiling.** Repeated conditional transitions, batched option repricing, EWMA/GARCH recursions, first-hit reductions and portfolio scenario aggregation. Keep a tested NumPy/SciPy oracle. Match inputs, precision and semantics before comparing time, peak memory and p95/p99 latency. C++ alone does not increase numerical accuracy. Preserve double precision and integer paise at accounting boundaries.

**8 GB laptop plan.** A 10,000 × 391 float64 matrix needs about 29.8 MiB for one factor. Four such matrices approach the current 128 MiB per-output guard in aggregate, before temporaries. Reduce in chunks, share underlying scenarios across strikes, bound cached data and cap retained paths. Keep DuckDB's two-thread, 384 MB target. Measure total process memory separately. Begin serially. Add a bounded worker or release the GIL only if tests show capture starvation or missed deadlines and verify input lifetime, deterministic reduction and independent random streams.

## 7. Revised architecture

A modular local Python application can operate without generative models or distributed services. Reuse pybind11, CMake, Pydantic, DuckDB and Parquet. No new infrastructure is required for the audit.

| Stage | Input and responsibility | Output and failure behavior |
|---|---|---|
| 1. Read-only sources | Authorized stream, licensed historical data or explicit simulation | Provenance-tagged events. Isolate sources and fail closed on invalid access. |
| 2. Recording and time | Append observations, receipt sequence and quality events. Maintain point-in-time instruments and sessions. | Immutable journal and versioned partitions. Restart from verified checkpoint. |
| 3. Live/replay state | Same clock interface, latest coherent books and finalized timeframes. Separate counterfactual labels. | Snapshot ID with available-at cutoff. Incomplete coverage disables dependent computations. |
| 4. Research | Python estimates volatility and regime, validates models and meets as-of constraints. C++ performs pure calculations. | Model registry, forecast version, uncertainty and scenario summaries. Unvalidated versions restricted to research. |
| 5. Personalization | Local pseudonymous episodes join to archived snapshots. Outcomes become available only after horizon close. | Descriptive cohort report. No direct account or identity fields enter the engine. |
| 6. Scanner | Cheap eligibility check on updates, refresh on closed bars or material state changes, bounded expensive computations for shortlisted hypotheses. | Deduplicated candidates or abstentions with reasons. Supersede stale jobs, record scans and missed deadlines. No trade quota. |
| 7. Controls | Separate risk veto, exact proposal display, human decision, final risk and freshness recheck. | Single-use authorized paper intent only. Strategies have no order capability. |
| 8. Simulation and audit | Event-driven historical simulator or live-feed paper simulator with same lifecycle and costs. | Orders, fills, reconciled positions, model drift and audit metrics. No live dispatch. |

A future broker executor is outside the current build. It would require separate explicit authorization, account-holder consent, applicable regulatory and broker review, independently tested safeguards and reconciliation. A settings flag must never convert the existing paper adapter into a money-moving connection.

## 8. Revised roadmap and acceptance gates

The labels below describe proposed work only. Phase 2A should start only after its explicit prompt. Keep the original Phase 3–9 responsibilities.

| Sequence | Scope | Exit criteria |
|---|---|---|
| 2A.1 · Contracts and replay | Add envelopes and manifests, preserve old readers, fix event identity, clocks and sequence. | All 59 baseline checks remain green. Replay A/B/A, duplicate delivery, reordered input, late correction, restart and Parquet round-trip reproduce the expected ordered state. Old incomplete archives visibly flagged. |
| 2A.2 · Market context | Underlying and quote capture, sizes, OI, sessions, master versions, multi-series snapshots and candles. | Test both venues, exact boundaries, holiday shift, exceptional close, missing bars, volume resets, rollover and stale legs. Batch and streaming bars agree. Replaying a prefix cannot change prior features. |
| 2A.3 · Research baseline | Define horizons, outcomes, benchmark rates, persistence, rolling variance, EWMA and empirical path baselines. Start data coverage and personal accounting reports in parallel. | Pre-register targets and splits, reject future joins, reconcile totals, version fixtures and report unsupported labels. A lack of market data blocks empirical claims while synthetic engineering tests remain useful. |
| 3A · Forecast validation | Conditional paths, first passage, uncertainty, calibration, regime rules and cohort comparisons. | Independent references and deterministic fixtures pass. Publish walk-forward scores, support and uncertainty against frozen baselines. Retain an abstaining baseline if evidence fails. |
| 3B · Challenger models | GARCH, bootstrap, mean reversion, jumps and Bayesian pooling one at a time. | Each challenger must add held-out value under a predeclared criterion or remain experimental. Reject instability and unsupported complexity. |
| 4 · Strategy research | Pre-register trend continuation, range reversion and volatility expansion hypotheses, each with invalidation, timeout and no-trade rules. | Every scan has a decision reason. Include a no-trade comparator, deduplicate overlapping candidates and log all trials. No target number of trades. |
| 5 · Risk and exits | Exposure, liquidity, loss budgets, scenario VaR/ES, stress tests, hard veto, fixed and adaptive exits, re-entry as a new candidate. | Stale data, invalid limits, excessive costs and missing approvals block all paper submissions. Compare exits at equal initial monetary risk. No statistical estimate may override a hard veto. |
| 6 · Historical backtest | Point-in-time universe, event-driven fills and accounting, costs, sensitivity and regime reports. | Prevent same-bar hindsight. Simulate bid/ask, quantity, delays, partial fills, rejection, outages and nonfills. Reconcile all cash and positions. Report pessimistic bounds when execution detail is missing. |
| 7 · Dashboard | Local Streamlit views for quality, recorded data, forecast reliability, uncertainty and exact paper terms. | Distinct synthetic, replay and live-feed paper badges. Demonstrate rejection, revision, timeout, replayed approval and expired model behavior. |
| 8 · Live-feed paper | Read-only data with human-approved simulated orders, independent ledger and daily reconciliation. | Complete monitored sessions across supported conditions. No unaccounted fills, duplicate intents or stale approvals. Simulate recovery after crashes. Publish latency and drawdown reports before review. |
| 9 · Separate future decision | Account-holder and regulatory review of possible real execution. | Disabled. Passing tests or paper performance never automatically grants authorization. |

## 9. Testing and empirical acceptance protocol

**Data and operations.** Replay a known session with a fixed clock. Compare event IDs, bars, forecasts and hypothetical decisions after restart. Require no silent drops. If data cannot be recovered, mark the affected horizon unusable. Before continuous operation, test at least one authorized complete session on each venue plus burst, reconnect, expired token, clock drift and disk-full fixtures. Record throughput, peak resident memory, per-stream lag and time to recovery on the actual i3. Freeze latency and freshness budgets before the test. A late forecast cannot become a current candidate.

**Temporal integrity.** Fit scalers, thresholds, regime boundaries, block lengths and calibrators on earlier sessions only. Use expanding or rolling training windows, a subsequent validation/calibration segment and an untouched final period. Purge labels crossing boundaries and embargo adjacent overlaps by the longest forward horizon. Hold simultaneous NIFTY and SENSEX sessions together. Never tune on the final holdout. Mutation test: change future quotes and confirm earlier as-of results remain identical.

**Metrics and evidence.** Compare returns against zero-change and historical distributions, volatility against persistence and EWMA, and barrier events against past conditional base rates. Use MAE and quantile loss or CRPS for distributions, QLIKE against a documented positive variance proxy, Brier and log loss for probabilities, plus reliability tables and interval coverage. Record raw and calibrated scores, predicted versus observed rates, sample sizes, distinct sessions, abstentions and missing coverage. Use a day-block paired interval for score differences. Thousands of correlated scans within one day are not thousands of independent days.

**Promotion policy, proposed.** Before fitting, freeze the primary metric, economically meaningful improvement, allowable calibration error, minimum independent support derived from desired precision, risk budget, latency target and multiple-comparison policy. For a lower-is-better score require the upper end of a paired 95% interval for model-minus-baseline to be below the negative improvement margin, acceptable calibration and no failed safety gate. If sample support is inadequate, report inconclusive. No thresholds were selected from synthetic data.

**Regimes and personalization.** Use lagged trend strength and realized-volatility percentiles with training-only thresholds, hysteresis and an unknown state. Trend and volatility can coexist. Tag expiry and weekday independently from actual calendar records. Report NIFTY and SENSEX separately across trends, sideways periods, high volatility, expiry/non-expiry, days to expiry, every weekday including Tuesday, time of day and liquidity. Compare Tuesdays inside matched expiry groups. Do not attribute an expiry effect to a weekday. Flag thin intersections and evaluate pooled versus personalized forecasts on the same later sessions.

**Economics and safety.** Measure net expectancy, exposure, turnover, costs, drawdown, tail losses and outcomes under wider spreads, slower approvals and fewer fills. Vary one hypothesis at a time, record discarded variants and retain no-trade periods. Compare baseline versus adaptive exits with identical opportunity sets. A good Brier score does not prove positive net returns. Confirm alert or risk veto on drift, lack of liquidity and inconsistent positions. Test concurrent approval consumption, cancellation and unknown state after a restart.

## 10. Audit execution record

Linux x86-64 using the existing compiled extension and existing build directory. These were reruns, not a fresh Windows build. No authenticated feed, personal analysis, model fitting or live orders.

| Command | Outcome |
|---|---|
| python -m pytest -q | 57 passed in 3.08 s including loopback transport and numerical reference tests |
| ctest --test-dir build --output-on-failure | 2 of 2 passed, probe and quant |
| python -m research.benchmark | All seven workloads completed, see section 6 |

Two additional in-memory diagnostics are described in sections 3 and 5. They expose limitations and are not counted as automated passes. No test files were added.

### Recheck on Windows 11

Use the README full setup first for a clean machine. From a configured project root in PowerShell with the Release extension installed, run

```powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pytest -q
& .\.venv\Scripts\ctest.exe --test-dir build -C Release --output-on-failure
& $py -m research.benchmark
```

These checks require no broker credentials. Retain the local logs and dependency versions for comparison. The next implementation decision is the scope of Phase 2A, with replay correctness first.
