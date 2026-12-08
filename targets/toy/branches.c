#include <stdio.h>

int main(void) {
    int first = getchar();
    if (first == 'A') {
        puts("A branch");
    } else {
        puts("other branch");
    }
    return 0;
}
