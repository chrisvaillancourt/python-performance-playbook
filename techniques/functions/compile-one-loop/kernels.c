#include <stddef.h>
#include <stdlib.h>
#include <wchar.h>

int edit_distance(const wchar_t *a, size_t height, const wchar_t *b, size_t width) {
    int *row = malloc((width + 1) * sizeof(int));
    if (row == NULL) return -1;
    for (size_t j = 0; j <= width; j++) row[j] = (int)j;
    for (size_t i = 0; i < height; i++) {
        int diagonal = row[0];
        row[0] = (int)i + 1;
        for (size_t j = 0; j < width; j++) {
            int above = row[j + 1];
            int best = diagonal + (a[i] != b[j]);
            if (above + 1 < best) best = above + 1;
            if (row[j] + 1 < best) best = row[j] + 1;
            row[j + 1] = best;
            diagonal = above;
        }
    }
    int distance = row[width];
    free(row);
    return distance;
}

double largest_drop(const double *prices, size_t count) {
    if (count == 0) return 0.0;  // C would read whatever lies there.
    double peak = prices[0], drop = 0.0;
    for (size_t i = 0; i < count; i++) {
        if (prices[i] > peak) peak = prices[i];
        else if (peak - prices[i] > drop) drop = peak - prices[i];
    }
    return drop;
}

long clamp(long value, long low, long high) {
    return value < low ? low : value > high ? high : value;
}
