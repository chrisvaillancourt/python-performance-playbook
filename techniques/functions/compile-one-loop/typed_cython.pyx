# cython: language_level=3, boundscheck=False, wraparound=False, freethreading_compatible=True
"""The same loops with C types."""

from cpython.mem cimport PyMem_Free, PyMem_Malloc
from cpython.unicode cimport PyUnicode_AsUCS4Copy


def edit_distance(str a, str b):
    cdef Py_ssize_t width = len(b)
    cdef Py_UCS4 *letters = PyUnicode_AsUCS4Copy(b)  # Much faster to index than a str.
    cdef int *row = <int *> PyMem_Malloc((width + 1) * sizeof(int))
    if row is NULL:
        PyMem_Free(letters)
        raise MemoryError
    cdef Py_ssize_t i, j
    cdef int diagonal, above, best
    cdef Py_UCS4 x
    for j in range(width + 1):
        row[j] = <int> j
    for i in range(len(a)):
        x = a[i]
        diagonal = row[0]
        row[0] = <int> i + 1
        for j in range(width):
            above = row[j + 1]
            best = diagonal + (x != letters[j])
            best = min(best, above + 1, row[j] + 1)
            row[j + 1] = best
            diagonal = above
    best = row[width]
    PyMem_Free(row)
    PyMem_Free(letters)
    return best


def largest_drop(const double[::1] prices):
    if prices.shape[0] == 0:  # boundscheck=False would read whatever lies there.
        raise IndexError("no prices")
    cdef double peak = prices[0], drop = 0.0, price
    cdef Py_ssize_t i
    for i in range(prices.shape[0]):
        price = prices[i]
        if price > peak:
            peak = price
        elif peak - price > drop:
            drop = peak - price
    return drop


def clamp(long value, long low, long high):
    return low if value < low else high if value > high else value
