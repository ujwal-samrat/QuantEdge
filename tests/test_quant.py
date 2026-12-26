"""Synthetic inputs. Independent direct formulas and numerical differentiation."""

import numpy as np
from numpy.testing import assert_allclose as close
import pytest
from scipy.stats import norm
from scipy.optimize import brentq
import _quantedge as q

C, P = q.Side.CALL, q.Side.PUT


def ref(side, s, k, t, r, d, v):
    sign = 1 if side == C else -1
    w = v * np.sqrt(t)
    z = (np.log(s / k) + (r - d + v * v / 2) * t) / w
    return sign * (
        s * np.exp(-d * t) * norm.cdf(sign * z)
        - k * np.exp(-r * t) * norm.cdf(sign * (z - w))
    )


@pytest.mark.parametrize("ddof", [0, 1])
def test_stats(ddof):
    gen = np.random.default_rng(32)
    x, y = gen.normal(size=(2, 131))
    close(q.mean(x), np.mean(x))
    close(q.variance(x, ddof), np.var(x, ddof=ddof))
    close(q.stddev(x, ddof), np.std(x, ddof=ddof))
    close(q.covariance(x, y, ddof), np.cov(x, y, ddof=ddof)[0, 1])
    close(q.correlation(x, y), np.corrcoef(x, y)[0, 1])
    for w in [1 + ddof, 3, 16, 64, 131]:
        a = np.lib.stride_tricks.sliding_window_view(x, w)
        close(
            q.rolling(x, w, ddof),
            np.stack([a.mean(1), a.var(1, ddof=ddof), a.std(1, ddof=ddof)], 1),
            atol=1e-14,
        )
    close(q.variance(1e12 + np.arange(7), ddof), np.arange(7).var(ddof=ddof))
    close(q.rolling(1e12 + np.arange(17), 4, ddof)[:, 1], np.arange(4).var(ddof=ddof))


def test_returns():
    x = np.array([90, 100, 98, 101, 103, 105.0])[::-1]
    close(q.log_returns(x), np.diff(np.log(x)))
    close(q.pct_returns(x), np.diff(x) / x[:-1] * 100)
    close(q.log_returns([1e-200, 1e200]), [400 * np.log(10)])
    close(q.pct_returns([100, 105]), [5])


def test_normal():
    for z in (-20, -9, -1, 0, 0.4, 8):
        close(q.normal_cdf(z), norm.cdf(z), rtol=1e-13)
        close(q.normal_pdf(z), norm.pdf(z), rtol=1e-13)


@pytest.mark.parametrize("side", [C, P])
def test_grid(side):
    k = np.linspace(60, 150, 257)
    for t, r, d, v in [
        (1, 0.05, 0, 0.2),
        (0.01, -0.01, 0.02, 0.7),
        (3, 0.03, 0.01, 0.15),
        (1e-8, 0, 0, 0.0001),
    ]:
        o = q.Option(side, 100, 100, t, r, d)
        actual = q.price_batch(o, k, v)
        close(actual, ref(side, 100, k, t, r, d, v), atol=1e-12, rtol=1e-12)
        assert (actual >= 0).all()
        assert (np.diff(actual) * (1 if side == P else -1) >= -1e-12).all()
        assert (np.diff(actual, 2) >= -1e-12).all()


@pytest.mark.parametrize("side", [C, P])
def test_derivatives(side):
    args = np.array([107.0, 103.0, 0.45, 0.06, 0.025, 0.31])

    def f(i, h):
        a = args.copy()
        a[i] += h
        return ref(side, *a)

    def derivative(i, h=1e-5):
        return (f(i, h) - f(i, -h)) / (2 * h)

    g = q.greeks(q.Option(side, *args[:-1]), args[-1])
    close(g.price, f(0, 0), rtol=1e-13)
    close(
        [g.delta, g.theta, g.vega, g.rho],
        [derivative(0, 0.001), -derivative(2), derivative(5), derivative(3)],
        rtol=2e-7,
    )
    close(g.gamma, (f(0, 0.01) - 2 * g.price + f(0, -0.01)) / 0.01**2, rtol=2e-6)
    s, _, _, r, d, v = args
    close(
        g.theta + 0.5 * v * v * s * s * g.gamma + (r - d) * s * g.delta - r * g.price,
        0,
        atol=1e-12,
    )


def test_parity():
    for v in [0, 1e-11, 0.3, 2]:
        a, b = [
            q.price(q.Option(side, 98, 102, 1.2, 0.03, 0.012), v) for side in [C, P]
        ]
        close(a - b, 98 * np.exp(-0.012 * 1.2) - 102 * np.exp(-0.03 * 1.2), atol=2e-13)


@pytest.mark.parametrize("side", [C, P])
def test_iv(side):
    for k, t, v in [(100, 0.5, 0.19), (135, 1, 0.24), (95, 0.01, 1.5), (82, 2, 3.0)]:
        args = (side, 100, k, t, 0.05, 0.015)
        p = ref(*args, v)
        expected = brentq(lambda x: ref(*args, x) - p, 1e-7, 8)
        o = q.Option(*args)
        for guess in [1e-12, 0.2, 150]:
            close(q.implied_vol(o, p, guess), expected, atol=2e-11, rtol=1e-11)


def test_boundary():
    for side, p in [(C, 0), (P, 10)]:
        o = q.Option(side, 90, 100, 0, 0.04, 0.03)
        assert q.price(o, 0.2) == p
        assert q.mc_price(o, 0.2, 10, 1).se == 0
        with pytest.raises(ValueError):
            q.greeks(o, 0.2)
        with pytest.raises(ValueError):
            q.implied_vol(o, p)
        o = q.Option(side, 90, 100, 1, 0)
        assert q.price(o, 0) == p and q.implied_vol(o, p) == 0
        for invalid in [p - 0.1, 90 if side == C else 100, np.inf, np.nan]:
            with pytest.raises(ValueError):
                q.implied_vol(o, invalid)
    o = q.Option(C, 100, 100, 1, 0)
    close(q.price(o, 1e-12), 100e-12 / np.sqrt(2 * np.pi), rtol=1e-13)
    close(q.implied_vol(o, q.price(o, 1e-12)), 1e-12, rtol=1e-9)


def test_paths():
    a = q.gbm_paths(100, 0.5, 0.04, 0.3, 40000, 4, 123)
    assert a.shape == (40000, 5) and np.all(a[:, 0] == 100) and np.all(a > 0)
    assert np.array_equal(a, q.gbm_paths(100, 0.5, 0.04, 0.3, 40000, 4, 123))
    assert not np.array_equal(a, q.gbm_paths(100, 0.5, 0.04, 0.3, 40000, 4, 124))
    ret = np.diff(np.log(a), axis=1)
    close(ret.mean(), (0.04 - 0.3**2 / 2) * 0.125, atol=0.0016)
    close(ret.std(), 0.3 * np.sqrt(0.125), rtol=0.015)
    close(
        q.gbm_paths(100, 1, 0.03, 0, 1, 4, 0)[0], 100 * np.exp(0.03 * np.arange(5) / 4)
    )
    close(q.gbm_paths(100, 0, 0.03, 0.1, 2, 4, 1), 100)


@pytest.mark.parametrize("side", [C, P])
def test_mc(side):
    o = q.Option(side, 100, 104, 0.8, 0.06, 0.02)
    n = 120000
    e = q.mc_price(o, 0.28, n, 123)
    assert abs(e.price - ref(side, 100, 104, 0.8, 0.06, 0.02, 0.28)) < 5 * e.se
    s = q.gbm_paths(100, 0.8, 0.04, 0.28, n, 1, 123)[:, 1]
    x = np.exp(-0.06 * 0.8) * np.maximum((s - 104) * (1 if side == C else -1), 0)
    se = x.std(ddof=1) / np.sqrt(n)
    close(
        [e.price, e.se, e.low, e.high],
        [
            x.mean(),
            se,
            x.mean() - norm.ppf(0.975) * se,
            x.mean() + norm.ppf(0.975) * se,
        ],
        rtol=1e-11,
    )
    assert q.mc_price(o, 0, 20, 10).se == 0


def test_invalid():
    o = q.Option(C, 100, 100, 1, 0.03)
    for f in [
        lambda: q.mean([]),
        lambda: q.stddev([1]),
        lambda: q.variance([1, 2], 2),
        lambda: q.correlation([1, 1], [2, 3]),
        lambda: q.covariance([1, 2], [1]),
        lambda: q.log_returns([1, 0]),
        lambda: q.pct_returns([-2, 1]),
        lambda: q.rolling([1, 2], 3),
        lambda: q.mean([[1, 2]]),
        lambda: q.mean([np.nan]),
        lambda: q.normal_pdf(np.inf),
        lambda: q.price(o, -1),
        lambda: q.greeks(o, 0),
        lambda: q.implied_vol(o, 1, 0),
        lambda: q.price_batch(o, [1, 0], 0.2),
        lambda: q.mc_price(o, 0.2, 1, 0),
        lambda: q.gbm_paths(1, 1, 0, 0.2, 100000, 500, 1),
        lambda: q.gbm_paths(1, -1, 0, 0.2, 1, 1, 1),
        lambda: q.gbm_paths(1, 1, 1000, 0.2, 1, 1, 1),
    ]:
        with pytest.raises(ValueError):
            f()
    for i in range(5):
        args = [100.0, 100.0, 1.0, 0.05, 0.0]
        args[i] = np.nan
        with pytest.raises(ValueError):
            q.price(q.Option(C, *args), 0.1)


def test_small_total_volatility_and_seeded_reference():
    # Numerical quadrature of the payoff avoids the BSM CDF subtraction.
    from scipy.integrate import quad

    w = 1e-8
    k = 100 * np.exp(w)
    o = q.Option(C, 100, k, 1, 0)
    z0 = (np.log(k / 100) + w * w / 2) / w
    expected = quad(
        lambda z: k * np.expm1(w * (z - z0)) * norm.pdf(z), z0, 12, epsabs=1e-16
    )[0]
    close(q.price(o, w), expected, atol=2e-14, rtol=1e-8)
    close(q.implied_vol(o, q.price(o, w), 1e-12), w, rtol=1e-8)
    # Independent NumPy random stream, same risk-neutral terminal distribution.
    n = 100000
    x = np.random.default_rng(191).normal(size=n)
    y = np.exp(-0.05) * np.maximum(100 * np.exp(0.03 + 0.2 * x) - 100, 0)
    e = q.mc_price(q.Option(C, 100, 100, 1, 0.05), 0.2, n, 42)
    assert abs(e.price - y.mean()) < 5 * np.hypot(e.se, y.std(ddof=1) / np.sqrt(n))
