#include "quant.hpp"
#include <random>
namespace qe {
namespace {
class Step {
  std::mt19937_64 gen;
  std::normal_distribution<double> normal;
  double drift, scale;

public:
  Step(double mu, double vol, double dt, std::uint64_t seed) : gen(seed) {
    if (checked(vol) < 0 || checked(dt) < 0)
      throw std::invalid_argument("negative volatility or time");
    scale = checked(vol * std::sqrt(dt));
    drift = checked(checked(mu) * dt - 0.5 * scale * scale);
  }
  double operator()(double s) {
    double next = checked(s * std::exp(drift + scale * normal(gen)));
    if (next <= 0)
      throw std::invalid_argument("path underflow");
    return next;
  }
};
} // namespace
void paths(double spot, double years, double drift, double vol, int count,
           int steps, std::uint64_t seed, std::span<double> out) {
  if (checked(spot) <= 0 || checked(years) < 0 || count < 1 || steps < 1 ||
      out.size() != size_t(count) * (size_t(steps) + 1))
    throw std::invalid_argument("invalid path parameters");
  Step step(drift, vol, years / steps, seed);
  size_t k = 0;
  for (int i = 0; i < count; ++i) {
    double s = spot;
    out[k++] = s;
    for (int j = 0; j < steps; ++j) {
      s = step(s);
      out[k++] = s;
    }
  }
}
Estimate monte_carlo(Option o, double vol, int count, std::uint64_t seed) {
  if (count < 2)
    throw std::invalid_argument("need >=2 draws");
  double analytic = price(o, vol);
  if (vol == 0 || o.years == 0)
    return {analytic, 0, analytic, analytic};
  Step step(o.rate - o.yield, vol, o.years, seed);
  double discount = std::exp(-o.rate * o.years),
         sign = o.side == Side::Call ? 1 : -1;
  double mean = 0, m2 = 0;
  for (int i = 0; i < count; ++i) {
    double x =
        checked(discount * std::max(0., sign * (step(o.spot) - o.strike)));
    double delta = x - mean;
    mean += delta / (i + 1);
    m2 += delta * (x - mean);
  }
  double se = std::sqrt(checked(m2) / (count - 1) / count);
  double radius = 1.959963984540054 * se;
  return {mean, se, checked(mean - radius), checked(mean + radius)};
}
} // namespace qe
