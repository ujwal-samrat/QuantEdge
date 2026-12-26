#include "probe.hpp"
#include <bit>

int qe::bit_count(unsigned int value) noexcept {
    return std::popcount(value);
}
