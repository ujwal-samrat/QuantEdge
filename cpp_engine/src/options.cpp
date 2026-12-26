#include "quant.hpp"
#include <algorithm>
#include <limits>
#include <numbers>
#include <numeric>
namespace qe {
namespace {
struct Model {
  Option o;
  double a, b, root, sign, logm, discount;
  explicit Model(Option p) : o(p) {
    if (checked(o.spot) <= 0 || checked(o.strike) <= 0 || checked(o.years) < 0)
      throw std::invalid_argument(
          "positive spot/strike and nonnegative years required");
    a = checked(o.spot * std::exp(-checked(o.yield) * o.years));
    discount = checked(std::exp(-checked(o.rate) * o.years));
    root = std::sqrt(o.years);
    sign = o.side == Side::Call ? 1 : -1;
    set_strike(o.strike);
  }
  void set_strike(double k) {
    b = checked(k * discount);
    if (a <= 0 || b <= 0)
      throw std::invalid_argument("nonpositive strike or discount underflow");
    logm = std::abs(a - b) < b / 2 ? std::log1p((a - b) / b)
                                   : std::log(a) - std::log(b);
  }
  double lower() const { return std::max(sign * (a - b), 0.); }
  double upper() const { return sign > 0 ? a : b; }
  double value(double vol) const {
    if (checked(vol) < 0)
      throw std::invalid_argument("negative volatility");
    double w = checked(vol * root);
    if (!w)
      return lower();
    if (a == b)
      return a * std::erf(w / (2 * std::numbers::sqrt2));
    // Evaluate the out-of-money side and recover the other with parity.
    double z = std::abs(logm) / w;
    if (z - w / 2 > 39)
      return lower();
    // For tiny w, integrate the normal density over the narrow interval
    // with the midpoint expansion rather than subtracting nearly equal CDFs.
    if (w < 1e-5) {
      double integral = pdf(z) * w * (1 + (z * z - 1) * w * w / 24);
      double time_value =
          std::min(a, b) * integral - std::abs(a - b) * cdf(-z - w / 2);
      return std::clamp(lower() + time_value, lower(), upper());
    }
    double extra =
        std::min(a, b) * cdf(w / 2 - z) - std::max(a, b) * cdf(-w / 2 - z);
    return std::clamp(lower() + extra, lower(), upper());
  }
};
} // namespace
double price(Option o, double vol) { return Model(o).value(vol); }
Greeks greeks(Option o, double vol) {
  Model m(o);
  double p = m.value(vol), w = vol * m.root;
  if (w == 0)
    throw std::invalid_argument("Greeks require time and volatility > 0");
  double d1 = m.logm / w + w / 2, d2 = d1 - w, s = m.sign;
  double u = s * m.a * cdf(s * d1), v = s * m.b * cdf(s * d2),
         h = m.a * pdf(d1);
  return {p,
          checked(u / o.spot),
          checked(h / o.spot / o.spot / w),
          checked(o.yield * u - o.rate * v - h * vol / (2 * m.root)),
          checked(h * m.root),
          checked(v * o.years)};
}
double iv(Option o, double premium, double guess) {
  Model m(o);
  if (!o.years || checked(premium) < m.lower() || premium >= m.upper() ||
      checked(guess) <= 0)
    throw std::invalid_argument(
        "expiry, impossible premium or nonpositive guess");
  if (premium == m.lower())
    return 0;
  // Solve for total volatility. Keep the bracket even when vega vanishes.
  double lo = 0, hi = 1;
  while (m.value(hi / m.root) < premium) {
    if (hi >= 128)
      throw std::runtime_error("could not bracket volatility");
    hi *= 2;
  }
  double w = guess * m.root;
  if (!(w > lo && w < hi))
    w = hi / 2;
  for (int i = 0; i < 256; ++i) {
    double err = m.value(w / m.root) - premium;
    if (err == 0)
      return checked(w / m.root);
    if (err > 0)
      hi = w;
    else
      lo = w;
    if (hi - lo <= 1e-13 * hi)
      return checked(std::midpoint(lo, hi) / m.root);
    double z = m.logm / w + w / 2;
    double slope = std::isfinite(z) ? m.a * pdf(z) : 0;
    double next = slope > 0 ? w - err / slope : lo;
    // Force periodic bisections to guarantee progress even in the tails.
    w = (i % 3 != 2 && lo < next && next < hi) ? next : std::midpoint(lo, hi);
  }
  throw std::runtime_error("IV did not converge");
}
void batch(Option common, Series strikes, double vol, std::span<double> out) {
  if (strikes.empty() || out.size() != strikes.size())
    throw std::invalid_argument("invalid strike vector");
  common.strike = strikes.front();
  Model m(common);
  for (size_t i = 0; i < out.size(); ++i) {
    m.set_strike(strikes[i]);
    out[i] = m.value(vol);
  }
}
} // namespace qe
