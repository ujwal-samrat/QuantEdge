"""Build, install and check QuantEdge in a private Python 3.12 environment."""
import json
import os
from pathlib import Path
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def run(*args, cwd=ROOT, capture=False):
    return subprocess.run(args, cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def main():
    if sys.prefix == sys.base_prefix or sys.version_info[:2] != (3, 12):
        raise SystemExit("Run with the Python 3.12 virtual environment interpreter.")
    py = sys.executable
    os.environ["PATH"] = str(Path(py).parent) + os.pathsep + os.environ["PATH"]
    run(py, "-m", "pip", "check")
    run("cmake", "-S", ".", "-B", "build/verify", "-DCMAKE_BUILD_TYPE=Release",
        f"-DPython_EXECUTABLE={py}")
    run("cmake", "--build", "build/verify", "--config", "Release", "--parallel", "2")
    run("ctest", "--test-dir", "build/verify", "-C", "Release",
        "--no-tests=error", "--output-on-failure")
    run("cmake", "--install", "build/verify", "--config", "Release",
        "--prefix", sysconfig.get_path("platlib"))
    run(py, "-m", "pytest", "-q")
    with TemporaryDirectory() as folder:
        run(py, "-c", "import _quantedge as q; assert q.bit_count(13)==3", cwd=folder)
        cli = [py, "-m", "python_core.pipeline"]
        run(*cli, "demo", cwd=folder)
        run(*cli, "import", "data/simulated.parquet", cwd=folder)
        lines = run(*cli, "replay", "history", cwd=folder, capture=True).splitlines()
        rows = [json.loads(line) for line in lines]
        if (len(rows) != 12 or any(row["source"] != "synthetic" for row in rows)
                or {row["contract"]["index"] for row in rows} != {"NIFTY", "SENSEX"}):
            raise RuntimeError("Unexpected replay data")
        print("Verified 12 synthetic ticks from both indices outside the source tree.")


if __name__ == "__main__":
    main()
