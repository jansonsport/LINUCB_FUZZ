#define SCALE 3u

unsigned expressions(unsigned x) {
    return ((x + 0x20u) * SCALE) ^ (x >> 2);
}
