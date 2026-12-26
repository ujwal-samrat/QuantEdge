# Phase 2 timings

Run `python -m research.benchmark` after the Release build. Synthetic inputs only.
GCC 14.2, one process, no explicit workers. Times include Python dispatch and
output allocation, excluding input setup. Each cell is the median of seven groups
of five calls after one validation call. A ratio above one favors C++.

Linux x86_64 3.12.16 NumPy 2.5.5 SciPy 1.18.1
| Workload | C++ ms | Reference ms | Reference / C++ |
|---|---:|---:|---:|
| Variance 100k | 0.38051 | 0.14700 | 0.39x |
| Log returns 100k | 0.80559 | 0.19144 | 0.24x |
| Rolling 100k, w=32 | 1.06238 | 16.01204 | 15.07x |
| BSM 50 | 0.00478 | 0.00807 | 1.69x |
| BSM 100k | 4.14310 | 2.11986 | 0.51x |
| GBM 4096 x 64 | 7.90971 | 5.96567 | 0.75x |
| MC call 100k | 4.28940 | 2.21563 | 0.52x |

The reference uses NumPy variance with ddof 1, diff of log prices, sliding windows
with mean and sample variance, SciPy ndtr for direct BSM, and NumPy normal draws
with vectorized cumulative log returns or terminal discounted payoffs. The rolling
comparison measures different algorithms (linear vs repeated window reductions).
The times do not isolate language speed. Path runs use different generators and
compare distributional properties in tests. The 50 strikes are a synthetic slice,
not a market sample. Measurements vary with machine, compiler and system load.

The small batch amortizes Python call overhead. The 100k vector favors SciPy.
The native MC estimator uses constant auxiliary memory instead of full draw
arrays. Given microsecond small batches and no measured worker advantage on the
target laptop, the engine stays serial. No Windows performance claim is made.
