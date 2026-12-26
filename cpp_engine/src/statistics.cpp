#include "quant.hpp"
#include <algorithm>
#include <numbers>
#include <vector>
namespace qe {
namespace {
void validate(size_t n, int d) {
  if ((d != 0 && d != 1) || n <= static_cast<size_t>(d))
    throw std::invalid_argument("need n > ddof and ddof 0 or 1");
}
// Chan merge. Block prefixes and suffixes permit expiry without subtracting
// large squared values.
struct Moment {
  size_t n = 0;
  double mean = 0, m2 = 0;
  Moment add(Moment b) const {
    if (!n)
      return b;
    if (!b.n)
      return *this;
    double w = double(b.n) / (n + b.n), diff = b.mean - mean;
    return {n + b.n, mean + w * diff, m2 + b.m2 + diff * (w * n) * diff};
  }
  Stats result(double origin, int d) const {
    double v = checked(m2 / (n - d));
    return {checked(origin + mean), v, std::sqrt(v)};
  }
};
} // namespace
Stats stats(Series x, int d) {
  validate(x.size(), d);
  Moment m;
  for (double a : x)
    m = m.add({1, checked(a) - x[0], 0});
  return m.result(x[0], d);
}
double covariance(Series x, Series y, int d) {
  if (x.size() != y.size())
    throw std::invalid_argument("unequal lengths");
  validate(x.size(), d);
  double mx = 0, my = 0, c = 0;
  for (size_t i = 0; i < x.size(); ++i) {
    double dx = (checked(x[i]) - x[0]) - mx, dy = (checked(y[i]) - y[0]) - my;
    mx += dx / (i + 1);
    my += dy / (i + 1);
    c += dx * (dy / (i + 1)) * i;
  }
  return checked(c / (x.size() - d));
}
double correlation(Series x, Series y) {
  double sx = stats(x, 1).stddev, sy = stats(y, 1).stddev;
  if (!sx || !sy)
    throw std::invalid_argument("constant input");
  return std::clamp(checked(covariance(x, y, 1) / sx / sy), -1., 1.);
}
void returns(Series x, std::span<double> out, bool log) {
  if (x.size() < 2 || out.size() != x.size() - 1)
    throw std::invalid_argument("need at least two prices");
  for (double a : x)
    if (checked(a) <= 0)
      throw std::invalid_argument("positive prices required");
  for (size_t i = 0; i < out.size(); ++i) {
    double r = (x[i + 1] - x[i]) / x[i];
    out[i] =
        checked(log ? (std::abs(r) < 0.5 ? std::log1p(r)
                                         : std::log(x[i + 1]) - std::log(x[i]))
                    : 100 * r);
  }
}
void rolling(Series x, int window, int d, std::span<double> out) {
  if (window < 1 || size_t(window) > x.size() ||
      out.size() != 3 * (x.size() - window + 1))
    throw std::invalid_argument("invalid window or output");
  validate(window, d);
  // Store suffix aggregates for the outgoing block and a single incoming
  // prefix.
  std::vector<Moment> suffix(window);
  for (size_t start = 0; start + window <= x.size(); start += window) {
    double origin = checked(x[start]);
    Moment tail, head;
    for (int j = window - 1; j >= 0; --j) {
      tail = tail.add({1, checked(x[start + j]) - origin, 0});
      suffix[j] = tail;
    }
    for (int j = 0; j < window && start + j + window <= x.size(); ++j) {
      if (j)
        head = head.add({1, checked(x[start + j + window - 1]) - origin, 0});
      auto a = suffix[j].add(head).result(origin, d);
      size_t k = 3 * (start + j);
      out[k] = a.mean;
      out[k + 1] = a.variance;
      out[k + 2] = a.stddev;
    }
  }
}
double pdf(double z) {
  checked(z);
  return std::exp(-0.5 * z * z) / std::sqrt(2 * std::numbers::pi);
}
double cdf(double z) {
  return 0.5 * std::erfc(-checked(z) / std::numbers::sqrt2);
}
} // namespace qe
