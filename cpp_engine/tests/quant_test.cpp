#include "quant.hpp"
#include <array>
using namespace qe;
int main() {
  std::array x{1., 2., 3.};
  if (stats(x).variance != 1 || covariance(x, x) != 1)
    return 1;
  Option o{Side::Call, 100, 100, 1, .05, 0};
  double c = price(o, .2);
  if (std::abs(c - 10.450583572185565) > 1e-11 ||
      std::abs(iv(o, c) - .2) > 1e-10)
    return 2;
  if (std::abs(greeks(o, .2).delta - .6368306511756191) > 1e-11)
    return 3;
  std::array<double, 6> a{}, b{};
  paths(100, 1, .05, .2, 2, 2, 42, a);
  paths(100, 1, .05, .2, 2, 2, 42, b);
  if (a != b || a[0] != 100 || a[3] != 100)
    return 4;
  try {
    iv(o, 105);
    return 5;
  } catch (const std::invalid_argument &) {
  }
  return 0;
}
