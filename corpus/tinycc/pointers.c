int pointer_access(unsigned index) {
    const int items[] = {7, 11, 13, 17};
    const int *item = items + (index % 4u);
    return *item;
}
