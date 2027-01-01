// A library to preload on Linux, for a diagnosis only. It takes over the small blocks of memory
// that the JIT asks for and hands them out from one arena, so that their places can be changed.
//
// SPREAD=1  one after the other, each at the beginning of a page, as the JIT does by itself
// SPREAD=3  the same in huge pages
// SPREAD=5  each with another distance from the beginning of its page
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/mman.h>

enum { HUGE_PAGES = 2, SHIFTED = 4 };
static const size_t TOTAL = 512UL << 20, HUGE = 2UL << 20, PAGE = 4096;
static char *arena, *next_block;
static int mode, count;
static void *(*real_mmap)(void *, size_t, int, int, int, off_t);
static int (*real_mprotect)(void *, size_t, int);
static int (*real_munmap)(void *, size_t);

static void set_up(void) {
    real_mmap = dlsym(RTLD_NEXT, "mmap");
    real_mprotect = dlsym(RTLD_NEXT, "mprotect");
    real_munmap = dlsym(RTLD_NEXT, "munmap");
    mode = atoi(getenv("SPREAD") ? getenv("SPREAD") : "0");
    if (!mode) return;
    char *block = real_mmap(0, TOTAL + HUGE, PROT_READ | PROT_WRITE | PROT_EXEC,
                            MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    arena = next_block = (char *)(((uintptr_t)block + HUGE - 1) & ~(HUGE - 1));
    madvise(arena, TOTAL, mode & HUGE_PAGES ? MADV_HUGEPAGE : MADV_NOHUGEPAGE);
}

static int is_ours(void *p) {
    return arena && (char *)p >= arena && (char *)p < arena + TOTAL;
}

void *mmap(void *address, size_t size, int protection, int flags, int file, off_t offset) {
    if (!real_mmap) set_up();
    int from_jit = address == 0 && file == -1 && protection == (PROT_READ | PROT_WRITE) &&
                   flags == (MAP_ANONYMOUS | MAP_PRIVATE) && size < 200000;
    if (!mode || !from_jit || next_block + size + 2 * PAGE > arena + TOTAL)
        return real_mmap(address, size, protection, flags, file, offset);
    char *block = next_block;
    next_block += size;
    if (mode & SHIFTED) {
        block += 64 * (count++ % 60);
        next_block += PAGE;
    }
    return block;
}

void *mmap64(void *address, size_t size, int protection, int flags, int file, off_t offset) {
    return mmap(address, size, protection, flags, file, offset);
}

int mprotect(void *address, size_t size, int protection) {
    if (!real_mprotect) set_up();
    return is_ours(address) ? 0 : real_mprotect(address, size, protection);
}

int munmap(void *address, size_t size) {
    if (!real_munmap) set_up();
    return is_ours(address) ? 0 : real_munmap(address, size);
}
