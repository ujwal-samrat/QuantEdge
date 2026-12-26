#pragma once
#include <cmath>
#include <cstdint>
#include <span>
#include <stdexcept>
namespace qe {
using Series = std::span<const double>;
inline double checked(double x) {
  if (!std::isfinite(x))
    throw std::invalid_argument("nonfinite value or numerical overflow");
  return x;
}
struct Stats {
  double mean, variance, stddev;
};
Stats stats(Series x, int ddof = 1);
double covariance(Series x, Series y, int ddof = 1);
double correlation(Series x, Series y);
void returns(Series prices, std::span<double> output, bool logarithmic);
void rolling(Series x, int window, int ddof, std::span<double> output);
double pdf(double z);
double cdf(double z);

enum class Side { Call, Put };
struct Option {
  Side side;
  double spot, strike, years, rate, yield;
};
struct Greeks {
  double price, delta, gamma, theta, vega, rho;
};
double price(Option o, double vol);
Greeks greeks(Option o, double vol);
double iv(Option o, double premium, double guess = 0.2);
void batch(Option common, Series strikes, double vol, std::span<double> output);

struct Estimate {
  double price, se, low, high;
};
void paths(double spot, double years, double drift, double vol, int count,
           int steps, std::uint64_t seed, std::span<double> output);
Estimate monte_carlo(Option o, double vol, int count, std::uint64_t seed);
} // namespace qe
