"""Run with python -m research.benchmark after a Release build."""

import platform
import statistics
import timeit
import numpy as np
import scipy
from scipy.special import ndtr
import _quantedge as qe


def main():
    n = 100_000
    x = np.random.default_rng(121).normal(100, 1, n)
    strikes = np.linspace(70, 130, n)
    opt = qe.Option(qe.Side.CALL, 100, 100, 0.5, 0.04, 0.01)

    def vector(k):
        w = 0.25 * np.sqrt(0.5)
        z = (np.log(100 / k) + (0.04 - 0.01 + 0.25**2 / 2) * 0.5) / w
        return 100 * np.exp(-0.01 * 0.5) * ndtr(z) - k * np.exp(-0.04 * 0.5) * ndtr(
            z - w
        )

    def paths():
        z = np.random.default_rng(91).standard_normal((4096, 64))
        z *= 0.2 / 8
        z += (0.04 - 0.2**2 / 2) / 64
        z = np.cumsum(z, axis=1, out=z)
        np.exp(z, out=z)
        z *= 100
        return np.column_stack((np.full(4096, 100.0), z))

    def mc():
        z = np.random.default_rng(91).standard_normal(n)
        s = 100 * np.exp((0.04 - 0.01 - 0.25**2 / 2) * 0.5 + 0.25 * np.sqrt(0.5) * z)
        a = np.maximum(s - 100, 0) * np.exp(-0.04 * 0.5)
        p = a.mean()
        se = a.std(ddof=1) / np.sqrt(n)
        return p, se, p - 1.95996398454 * se, p + 1.95996398454 * se

    def rolling():
        a = np.lib.stride_tricks.sliding_window_view(x, 32)
        v = a.var(axis=1, ddof=1)
        return np.column_stack((a.mean(axis=1), v, np.sqrt(v)))

    def measure(f):
        return statistics.median(timeit.repeat(f, number=5, repeat=7)) * 200

    print(
        platform.system(),
        platform.machine(),
        platform.python_version(),
        "NumPy",
        np.__version__,
        "SciPy",
        scipy.__version__,
    )
    print("| Workload | C++ ms | Reference ms | Reference / C++ |")
    print("|---|---:|---:|---:|")
    for name, c, r in [
        ("Variance 100k", lambda: qe.variance(x), lambda: np.var(x, ddof=1)),
        ("Log returns 100k", lambda: qe.log_returns(x), lambda: np.diff(np.log(x))),
        ("Rolling 100k, w=32", lambda: qe.rolling(x, 32), rolling),
        (
            "BSM 50",
            lambda: qe.price_batch(opt, strikes[:50], 0.25),
            lambda: vector(strikes[:50]),
        ),
        (
            "BSM 100k",
            lambda: qe.price_batch(opt, strikes, 0.25),
            lambda: vector(strikes),
        ),
        ("GBM 4096 x 64", lambda: qe.gbm_paths(100, 1, 0.04, 0.2, 4096, 64, 91), paths),
        ("MC call 100k", lambda: qe.mc_price(opt, 0.25, n, 91), mc),
    ]:
        a, b = c(), r()
        if name.startswith(("GBM", "MC")):
            assert (
                a.shape == b.shape
                if name.startswith("GBM")
                else abs(a.price - b[0]) < 6 * (a.se + b[1])
            )
        else:
            np.testing.assert_allclose(a, b, rtol=1e-10, atol=1e-12)
        t, u = measure(c), measure(r)
        print(f"| {name} | {t:.5f} | {u:.5f} | {u / t:.2f}x |")


if __name__ == "__main__":
    main()
