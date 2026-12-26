#include "probe.hpp"
#include "quant.hpp"
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
namespace py = pybind11;
using namespace pybind11::literals;
using Array = py::array_t<double, py::array::c_style | py::array::forcecast>;
using Output = py::array_t<double>;
using namespace qe;
static Series series(const Array &a) {
  if (a.ndim() != 1)
    throw std::invalid_argument("expected 1-D data");
  return {a.data(), size_t(a.size())};
}
static std::span<double> buffer(Output &a) {
  return {a.mutable_data(), size_t(a.size())};
}
PYBIND11_MODULE(_quantedge, m) {
  m.def("bit_count", &qe::bit_count, "value"_a);
  m.def("mean", [](const Array &x) { return stats(series(x), 0).mean; }, "x"_a);
  m.def(
      "variance",
      [](const Array &x, int d) { return stats(series(x), d).variance; }, "x"_a,
      "ddof"_a = 1);
  m.def(
      "stddev",
      [](const Array &x, int d) { return stats(series(x), d).stddev; }, "x"_a,
      "ddof"_a = 1);
  m.def(
      "covariance",
      [](const Array &x, const Array &y, int d) {
        return covariance(series(x), series(y), d);
      },
      "x"_a, "y"_a, "ddof"_a = 1);
  m.def(
      "correlation",
      [](const Array &x, const Array &y) {
        return correlation(series(x), series(y));
      },
      "x"_a, "y"_a);
  auto bind_returns = [&](const char *name, bool log) {
    m.def(
        name,
        [log](const Array &x) {
          auto s = series(x);
          Output out(s.empty() ? 0 : s.size() - 1);
          returns(s, buffer(out), log);
          return out;
        },
        "prices"_a);
  };
  bind_returns("log_returns", true);
  bind_returns("pct_returns", false);
  m.def(
      "rolling",
      [](const Array &x, int window, int d) {
        auto s = series(x);
        if (window <= 0 || window > x.size())
          throw std::invalid_argument("invalid window");
        Output out({x.size() - window + 1, py::ssize_t(3)});
        rolling(s, window, d, buffer(out));
        return out;
      },
      "x"_a, "window"_a, "ddof"_a = 1);
  m.def("normal_pdf", &pdf, "z"_a);
  m.def("normal_cdf", &cdf, "z"_a);
  py::enum_<Side>(m, "Side").value("CALL", Side::Call).value("PUT", Side::Put);
  py::class_<Option>(m, "Option")
      .def(py::init<Side, double, double, double, double, double>(), "side"_a,
           "spot"_a, "strike"_a, "years"_a, "rate"_a, "dividend"_a = 0.)
      .def_readonly("side", &Option::side)
      .def_readonly("spot", &Option::spot)
      .def_readonly("strike", &Option::strike)
      .def_readonly("years", &Option::years)
      .def_readonly("rate", &Option::rate)
      .def_readonly("dividend", &Option::yield);
  py::class_<Greeks>(m, "Greeks")
      .def_readonly("price", &Greeks::price)
      .def_readonly("delta", &Greeks::delta)
      .def_readonly("gamma", &Greeks::gamma)
      .def_readonly("theta", &Greeks::theta)
      .def_readonly("vega", &Greeks::vega)
      .def_readonly("rho", &Greeks::rho);
  m.def("price", &price, "option"_a, "vol"_a);
  m.def("greeks", &greeks, "option"_a, "vol"_a);
  m.def("implied_vol", &iv, "option"_a, "premium"_a, "guess"_a = 0.2);
  m.def(
      "price_batch",
      [](Option o, const Array &strikes, double vol) {
        auto s = series(strikes);
        Output out(strikes.size());
        batch(o, s, vol, buffer(out));
        return out;
      },
      "option"_a, "strikes"_a, "vol"_a);
  m.def(
      "gbm_paths",
      [](double spot, double years, double drift, double vol, int count,
         int steps, std::uint64_t seed) {
        if (count <= 0 || steps <= 0 ||
            size_t(count) * (size_t(steps) + 1) > 16777216)
          throw std::invalid_argument(
              "invalid shape or path output exceeds 128 MiB");
        Output out({count, steps + 1});
        paths(spot, years, drift, vol, count, steps, seed, buffer(out));
        return out;
      },
      "spot"_a, "years"_a, "drift"_a, "vol"_a, "count"_a, "steps"_a, "seed"_a);
  py::class_<Estimate>(m, "Estimate")
      .def_readonly("price", &Estimate::price)
      .def_readonly("se", &Estimate::se)
      .def_readonly("low", &Estimate::low)
      .def_readonly("high", &Estimate::high);
  m.def("mc_price", &monte_carlo, "option"_a, "vol"_a, "count"_a, "seed"_a);
}
