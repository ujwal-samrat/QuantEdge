# Units and numerical choices
One rupee equals 100 paise. Integer paise avoid floating-point drift in cash totals.
For L lots of U units, Q = L × U. Premium magnitude in paise is Q × per-unit price.
A synthetic example of 2 lots × 10 units × 125 paise gives 2500 paise (₹25).
This is premium only and says nothing about maximum loss or required margin.

For a future paper fill let s = +1 for buys and −1 for sells. With per-unit reference
R and executed price F, signed slippage is s × Q × (F − R). Positive means adverse.
Cash change is −s × Q × F − fees. Slippage is already reflected in F and must
not be deducted twice. A limit price does not guarantee a fill. Future simulation
must account for spread, latency, available depth and nonfills. Preserve exact
cost totals before rounding any displayed average entry price.

The probe counts set bits using C++20 std::popcount. Decimal 13 is binary 1101,
so Python must receive 3. This tests native interoperability without market assumptions.
No pricing model, probability forecast or performance estimate exists in Phase 0.

## Historical accounting
FIFO matches the earliest outstanding opposite fill first. For q matched units,
gross realized paise = q × opening sign × (exit price − entry price).
The sign is +1 for longs and −1 for shorts. Fees are deducted once for flat books.
Winning matches count positive gross FIFO fragments, not winning strategies.
Daily statement equity starts at zero and accumulates gross less fees by date.
Maximum drawdown is the largest running peak minus current equity, in paise.
This measures reported daily P&L declines only. It excludes intraday paths.

# Phase 2 • Numerical reference

Import `_quantedge as q`. Symbols below use q for the continuous dividend yield
when writing equations. All functions use binary64. Time costs are given with
auxiliary storage excluding output. Input conversion can cost O(n) time and space.
Finite real inputs only. Invalid domains and detected nonfinite results raise
ValueError, solver failure raises RuntimeError. Values below floating-point
resolution can round to zero. Extreme scales may exceed intermediate range even
when the exact final result exists. Scale inputs sensibly.

## Statistics

For one-dimensional observations x of length n, d is ddof (0 population or
1 sample, default 1), with n > d. Samples have equal weights. Missing values
are rejected. No automatic alignment, resampling or annualization occurs.

| Python API | Formula and interpretation | Units | Time / space |
|---|---|---|---|
| mean(x) | μ = Σxᵢ/n, the equally weighted center | input | O(n) / O(1) |
| variance(x,ddof) | Σ(xᵢ−μ)²/(n−d). Estimating the mean consumes one degree of freedom for independent identically distributed observations | input² | O(n) / O(1) |
| stddev(x,ddof) | √variance, restores the original scale | input | O(n) / O(1) |
| covariance(x,y,ddof) | Σ(xᵢ−μx)(yᵢ−μy)/(n−d), signed co-movement of paired samples | x units × y units | O(n) / O(1) |
| correlation(x,y) | cov/(sₓsᵧ), Pearson linear association | dimensionless | O(n) / O(1) |
| rolling(x,window,ddof) | evaluate mean, variance and standard deviation on each complete trailing window of w samples | same as above | O(n) / O(w) |
| log_returns(prices) | ln(Pᵢ/Pᵢ₋₁), additive over consecutive intervals | log fraction | O(n) / O(1) |
| pct_returns(prices) | 100(Pᵢ−Pᵢ₋₁)/Pᵢ₋₁, simple price change | percent, 5 means 5% | O(n) / O(1) |
| normal_pdf(z) | φ(z) = exp(−z²/2)/√(2π), density at standardized z | per unit z | O(1) / O(1) |
| normal_cdf(z) | Φ(z) = ∫ from −∞ to z of φ(u) du = erfc(−z/√2)/2 | probability | O(1) / O(1) |

The mean accepts one sample. Covariance and correlation require equal lengths.
Correlation rejects constant samples and clamps rounding to [−1,1]. Serial
dependence can defeat usual sample interpretations. Pearson correlation only
measures linear association. Standard deviation itself has finite-sample bias.

For stable moments, subtract a common origin before accumulation. Combine groups
A,B with counts a,b and mean difference Δ by shifting A's mean by Δb/(a+b)
and adding Δ²ab/(a+b) to the sum of their centered sums of squares. This follows
by expanding each deviation about the merged mean. Covariance uses the paired
online cross-product analog. For rolling windows, merge a suffix of one block
with a prefix of the next. This avoids subtracting stale squared totals.
Result shape (n−w+1,3), columns mean, variance, stddev. Row i ends at i+w−1.
Tests include offsets of 10¹². Variation below input resolution is unrecoverable.

Returns require at least two positive prices, output length n−1. No dividend
or split correction. log1p preserves small changes, separate logs avoid extreme
ratios. Normal tails use erfc directly. Use Φ(−z) for upper tails. The PDF can
underflow and the CDF can round to one. Tests compare against SciPy through
z = −20 at 1e−13 relative tolerance. No normality of real returns is asserted.

## European options

Construct `q.Option(q.Side.CALL, spot, strike, years, rate, dividend=0)` or
use `q.Side.PUT`. Construction stores values. Computations validate them.
S and K are positive and share a price unit U (e.g. index points).
Convert Phase 0 paise to rupees before combining with rupee inputs.
T ≥ 0 is a year fraction chosen by the caller (e.g. actual seconds / 31536000).
r and q are continuously compounded annual decimal rates. Negative rates are
accepted. Volatility σ ≥ 0 is annualized (0.20 for 20%). Prices are per unit,
before lot multipliers, costs and rounding.

Assume European exercise, a frictionless market, constant r, q, σ, continuous
trading and lognormal spot without jumps. Under risk-neutral valuation,
Sₜ at maturity is S exp((r−q−σ²/2)T + σ√T Z), Z standard normal.
The discounted expectation of max(s(Sₜ−K),0), s=+1 call or −1 put, splits into
an asset term and a cash term. The strike crossing gives d₂. Completing the
square in the asset integral shifts the normal variable by σ√T to give d₁.

    A = S exp(−qT)       B = K exp(−rT)       w = σ√T
    d₁ = ln(A/B)/w + w/2                    d₂ = d₁ − w
    V = s[A Φ(s d₁) − B Φ(s d₂)]
    Call − Put = A − B

`price(option,vol)` costs O(1) time and space. At expiry return intrinsic
value. At zero volatility return max(s(A−B),0). Evaluate the cheaper
out-of-money side and recover intrinsic value by parity. At A=B use
A erf(w/(2√2)). For w < 1e−5 integrate the narrow normal interval about
z=|ln(A/B)|/w with φ(z)w[1+(z²−1)w²/24], a midpoint Taylor expansion with
O(w⁵) absolute truncation for fixed z. Negligible extreme tails can be lost.
Clamp to no-arbitrage bounds. Tests compare with a direct SciPy formula
(atol and rtol 1e−12), parity, monotonicity, convexity and separate quadrature.
These are test tolerances, not universal error guarantees.

`price_batch(option,strikes,vol)` replaces the template strike, reuses common
discounts and returns a 1-D price array in order. O(n) time, O(1) extra space.
Shared volatility is a scenario assumption. A real volatility surface can
vary with strike and expiry.

### Greeks

`greeks(option,vol)` returns price and five partial derivatives together.
Differentiate V holding the other parameters fixed. Terms containing derivatives
of d cancel via Aφ(d₁)=Bφ(d₂). Let u=sAΦ(sd₁), v=sBΦ(sd₂), h=Aφ(d₁).

| Field | Derivative and formula | Interpretation and units |
|---|---|---|
| delta | ∂V/∂S = u/S | local price change per spot unit |
| gamma | ∂²V/∂S² = h/(S²w) | change of delta per spot unit, 1/U |
| theta | −∂V/∂T = qu−rv−hσ/(2√T) | U per elapsed year, divide by 365 for ACT/365 daily approximation |
| vega | ∂V/∂σ = h√T | U per 1.0 volatility, divide by 100 for one volatility point |
| rho | ∂V/∂r = Tv | U per 1.0 rate, divide by 100 for one percentage point |

All O(1) time and space. Positive T and σ required. At degeneracies the API
rejects the whole vector rather than picking conventions for kinks. Near expiry
gamma and theta can be very large. Local derivatives do not predict large moves.
Tests use central differences (relative tolerance 2e−7, gamma 2e−6) and the
BSM equation θ + σ²S²Γ/2 + (r−q)SΔ − rV = 0.

### Implied volatility

`implied_vol(option,premium,guess=0.2)` solves V(σ)=premium in U for annual
decimal σ. Require T>0, positive finite guess and L ≤ premium < H with
L=max(s(A−B),0), H=A for calls or B for puts. L maps to zero, H would require
infinite volatility. A price rounded to L cannot recover lost time value.

Because ∂V/∂w=h is positive in the interior, bracket total volatility from
zero by doubling an upper bound starting at 1 up to 128. Newton proposes
w − (V−premium)/h. Bisect when the slope vanishes, a step leaves the bracket,
or every third iteration. Return w/√T at a floating-point price match or
relative bracket width 1e−13. Raise after 256 iterations. O(iterations) time,
O(1) space. Flat vega amplifies quote error approximately as Δpremium/vega.
Cross-checks use SciPy brentq with absolute tolerance 2e−11 on selected cases,
including very poor starting guesses. A model-implied volatility is not a
forecast of realized volatility.

## Simulation

`gbm_paths(spot,years,drift,vol,count,steps,seed)` simulates dS=μS dt+σS dW.
Itô's rule for ln S contributes −σ²/2. Integrate over Δt=T/steps to get

    S(next) = S(now) exp((μ−σ²/2)Δt + σ√Δt Z)

The positive spot is in U, μ is an annual decimal scenario drift. Volatility
and time use the conventions above. Independent standard normals give exact
GBM transitions at grid times. Unseen between-grid crossings, jumps, volatility
clustering and liquidity are outside the model. Nonfinite or nonpositive
path levels raise. Rounding compounds over long paths. Output is float64
(count,steps+1) with the initial spot in column zero. Positive dimensions.
O(count × steps) time, O(1) auxiliary memory, 8 × count × (steps+1) output
bytes. Python caps each path matrix at 128 MiB. Use distinct seeds for separate
chunks to avoid replaying the same draws.

Each call creates a local mt19937_64 with an explicit unsigned 64-bit seed
and std::normal_distribution. Deterministic within a fixed toolchain and
runtime, O(1) expected cost per draw and fixed state. Standard libraries may
transform uniforms differently. Seeds do not guarantee identical paths across
Windows and Linux. Tests check repeatability, drift, dispersion and zero-risk limits.

`mc_price(option,vol,count,seed)` uses μ=r−q and one exact terminal step
per draw, since the European payoff depends only on maturity. For N≥2 draws

    Xᵢ = exp(−rT) max(s(Sᵢ−K),0)
    price = mean(X)                  se = sample_std(X)/√N
    low, high = price ± 1.95996398454 × se

Independent variances add, so averaging N draws divides variance by N.
All outputs are in U. Welford centered updates give O(N) time and O(1) space.
At expiry or zero volatility use the deterministic payoff with zero error.
Otherwise the interval is an approximate 95% repeated-sampling interval for
the model expectation using the central limit theorem. It measures sampling
error only. Small samples or rare payoffs can make coverage poor. All-zero
payoffs can even produce zero estimated error. Bounds are not clipped.
Compare with the closed form and rerun multiple seeds before interpreting
precision. Tests compare with NumPy sample statistics, independent draws and
the analytic value within a multiple of estimated sampling error.

**Risk-neutral exercise probabilities, delta and simulation intervals do not
estimate real-world trade win probabilities.** No drift is fitted to market data.
