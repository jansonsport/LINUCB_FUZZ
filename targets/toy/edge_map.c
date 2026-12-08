/* Uninstrumented collector for the fixed toy target. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static uint8_t *edges;
static size_t edge_count;

static void write_edges(void) {
    const char *path = getenv("LINUCB_EDGE_MAP");
    if (path == NULL)
        return;

    FILE *file = fopen(path, "wb");
    if (file == NULL)
        return;
    fwrite(edges, 1, edge_count, file);
    fclose(file);
}

void __sanitizer_cov_trace_pc_guard_init(uint32_t *start, uint32_t *stop) {
    if (start == stop || *start != 0)
        return;

    /* The toy executable has exactly one instrumented translation unit. */
    if (edges != NULL)
        abort();
    edge_count = (size_t)(stop - start);
    edges = calloc(edge_count, sizeof(*edges));
    if (edges == NULL || atexit(write_edges) != 0)
        abort();

    for (size_t index = 0; index < edge_count; ++index)
        start[index] = (uint32_t)(index + 1);
}

void __sanitizer_cov_trace_pc_guard(uint32_t *guard) {
    if (*guard != 0)
        edges[*guard - 1] = 1;
}
