#include "probe.hpp"

int main() {
    return qe::bit_count(0) == 0 && qe::bit_count(13) == 3 ? 0 : 1;
}
