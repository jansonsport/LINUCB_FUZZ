unsigned control(unsigned n) {
    unsigned total = 0;
    for (unsigned i = 0; i < n; ++i) {
        if (i % 2 == 0)
            total += i;
        else
            total ^= i;
    }
    return total;
}
