static int sign(int value) {
    return (0 < value) - (value < 0);
}

int compare_signs(int first, int second) {
    return sign(first) - sign(second);
}
