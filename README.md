# QuantEdge
Quantitative Options Trading and Decision Intelligence System for NIFTY and SENSEX.

Phase 2 adds a C++20 statistics, BSM, Greeks, IV and simulation library. Start with
the full Windows setup below for this phase. See [math and API](docs/MATHEMATICS.md)
and [measured benchmarks](docs/BENCHMARKS.md). The previous phase adds read-only market data and local statement analysis to the C++20 foundation.
No strategies, login, orders or execution. Use Python 3.12. [Data guide](docs/DATA.md)
covers file formats, limitations, authorized streaming and replay.

## Run the complete build and demo

After cloning or extracting, use Python 3.12 and a C++20 compiler. On Windows
install Visual Studio 2022 Build Tools with Desktop development with C++ and
the Windows SDK. From the repository root in PowerShell run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe scripts/verify.py
.\.venv\Scripts\python.exe -m python_core.pipeline demo
```

The GitHub Actions workflow runs the same verification on Ubuntu and Windows
for pushes and pull requests. It compiles the extension, runs CTest and pytest,
then checks a synthetic replay in a temporary directory without broker access.
The demo exits after generating sample quotes. No web server, forecasting service
or order entry is included. See [the audit](docs/QuantEdge-Audit.md) for known
replay and data limitations. Keep local credentials and statements out of Git.

## Quick start on Windows (no compiler or credentials needed for Phase 1)
Extract to a new directory, then run these commands from that directory in PowerShell.

```powershell
py -3.12 -m venv .venv
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pip install -e ".[dev]"
& $py -m python_core.pipeline demo
& $py -m python_core.pipeline import data/simulated.parquet
& $py -m python_core.pipeline replay history
& $py -m pytest tests/test_market.py -q
```

Expect 12 synthetic ticks, including calls and puts for both indices, and 15 tests.
Initial installation requires package access. The demo and tests run offline after
installation. One test opens a loopback socket. For the full suite including C++,
use the build instructions below.

## Windows 11 setup
Install 64-bit CPython 3.12 with the Python launcher, Git for Windows and Visual Studio
2022 Build Tools with Desktop development with C++, MSVC v143 and a Windows SDK.
Open PowerShell in the repository folder containing CMakeLists.txt.
Run Git initialization once for an extracted copy. Skip it for a clone.

```powershell
git init -b main
py -3.12 -m venv .venv
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
$cm = ".\.venv\Scripts\cmake.exe"
& $py -m pip install -e ".[dev]"
& $cm -S . -B build -G "Visual Studio 17 2022" -A x64 "-DPython_EXECUTABLE=$py"
& $cm --build build --config Release --parallel 2
& .\.venv\Scripts\ctest.exe --test-dir build -C Release --output-on-failure
$site = & $py -c "import sysconfig; print(sysconfig.get_path('platlib'))"
& $cm --install build --config Release --prefix "$site"
& $py -c "import _quantedge as q; print(q.bit_count(13))"
& $py -m pytest -q
```

Stop on any command failure. Expect 3 from the probe, two CTest passes and 57 pytest
passes. No activation or PowerShell policy change is needed. The editable install
covers Python only. Repeat build and install after native changes. Close Python
processes using the extension before replacing it. Reconfigure in a fresh build
directory if switching interpreters or compilers. Use parallelism 1 if memory is tight.

## Linux verification
With Python 3.12 development headers, GCC with C++20 support and Make installed, run in Bash.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DPython_EXECUTABLE="$(which python)"
cmake --build build --parallel 2
ctest --test-dir build --output-on-failure
cmake --install build --prefix "$(python -c 'import sysconfig; print(sysconfig.get_path("platlib"))')"
python -m pytest -q
```

Read [specification](docs/SPEC.md), [architecture](docs/ARCHITECTURE.md)
and [mathematics](docs/MATHEMATICS.md) before extending the foundation.

## Phase 2 example
Run after installation with the virtual environment interpreter. Inputs are synthetic.

```python
import _quantedge as qe
o = qe.Option(qe.Side.CALL, spot=100, strike=100, years=1, rate=.05, dividend=0)
g = qe.greeks(o, vol=.2)
print(g.price, g.delta, g.gamma, g.theta, g.vega, g.rho)
print(qe.implied_vol(o, g.price))
print(qe.price_batch(o, [90, 100, 110], .2))
e = qe.mc_price(o, .2, count=100000, seed=42)
print(e.price, e.se, e.low, e.high)
```

From the Windows shell used above, run the following checks. The price should
be about 10.450584. The benchmark prints a Markdown table.

```powershell
& $py -c "import _quantedge as q; print(q.price(q.Option(q.Side.CALL,100,100,1,.05),.2))"
& $py -m pytest tests/test_quant.py -q
& $py -m research.benchmark
```

A Python-only pip install does not compile the extension. Use CMake as shown above.
The package contains source, not precompiled extensions. Rebuild after upgrading.
