# Boundaries
Phase 0 has two independent components. python_core/contracts.py validates immutable
messages. cpp_engine/include and src define a standalone C++ library. Only bindings
depends on pybind11. The Python module _quantedge calls that library in process,
avoiding a service and network overhead on an 8 GB machine. CTest exercises the
library directly, while pytest checks the Python boundary and contract rules.

## Future flow
1. adapters will normalize read-only market input into ticks and chains. data holds
   ignored local datasets. research will use Parquet and DuckDB for reproducible replay.
2. Python orchestration will call pure C++ numerical functions. Strategies receive
   snapshots and return recommendations only. They receive no broker capability.
3. An independent risk gate must check exposure, loss limits, liquidity, quote age,
   costs and uncertainty. Missing information or a denial must block execution.
4. dashboard will display the exact proposal for human review. Only the execution
   coordinator may resolve stored references, verify an unexpired ALLOW and single-use
   human approval for identical terms, recheck risk and dispatch to a paper simulator.
   Changes require fresh approval. Reconcile fills against requested quantity and limit
   before updating positions. IDs alone confer no authority.
5. Live execution requires separate explicit authorization and regulatory review.
   C++ must never contact a broker.

config is reserved for nonsecret settings. No runtime switches exist. Keep local
secrets out of Git. Research, dashboard and broker packages are deferred until used.

## Phase 1 implementation
The market-data portion of step 1 is implemented. The rest of the future flow remains deferred.
The Provider protocol streams OptionTick values. Simulated, Historical and Angel
share this interface. The CLI explicitly selects the provider. Book maintains a
bounded latest quote per subscribed contract. Storage is downstream of validation.
Single-writer DuckDB keeps quote columns, UUIDs and insertion order. Parquet is
a portable snapshot. The statement importer never writes into this pipeline.
C++ and Phase 0 contracts remain unchanged. See [Data guide](DATA.md).

## Phase 2 numerical boundary
cpp_engine/include/quant.hpp declares the broker-independent C++20 API.
statistics.cpp consumes read-only spans and maintains window aggregates.
options.cpp holds discounting, closed forms and root finding. simulation.cpp owns
one local generator per invocation. bindings/module.cpp adapts NumPy buffers
and exposes immutable field views. No module imports a market adapter or reads
credentials. Input buffers must remain valid throughout each synchronous call.
The binding allocates outputs and accepts contiguous float64 arrays directly.
Noncontiguous or other numeric inputs may allocate a converted temporary.
The extension is serial and holds the GIL. Keep long research runs separate from
latency-sensitive feed capture. No order, strategy or dashboard changes.
