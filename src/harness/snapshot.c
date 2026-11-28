/*
 * Snapshot and restore of the complete lwIP state between fuzz inputs.
 * See snapshot.h for the idea. This file has three parts:
 *
 *   1. a small hash table that maps a heap pointer to its tracking record,
 *   2. the allocator that lwIP calls (fuzz_mem_malloc and friends),
 *   3. the snapshot and restore of globals and init blocks.
 *
 * This file is NOT compiled with fuzz_sections.h, so its own tables live in
 * the ordinary .bss section and are never overwritten by a restore.
 */
#include "snapshot.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ------------------------------------------------------------ sanitizers */

#if defined(__has_feature)
#if __has_feature(address_sanitizer)
#define FUZZ_HAVE_ASAN 1
#endif
#endif

#if defined(FUZZ_HAVE_ASAN)
#include <sanitizer/asan_interface.h>
#define FUZZ_POISON(p, n)   ASAN_POISON_MEMORY_REGION((p), (n))
#define FUZZ_UNPOISON(p, n) ASAN_UNPOISON_MEMORY_REGION((p), (n))
#else
#define FUZZ_POISON(p, n)   ((void)(p), (void)(n))
#define FUZZ_UNPOISON(p, n) ((void)(p), (void)(n))
#endif

/* Provided by every sanitizer runtime. Declared weak so that the plain
 * coverage build (no sanitizer) still links. */
extern void __sanitizer_print_stack_trace(void) __attribute__((weak));

/* fuzz_fatal
 * Report a harness-detected memory error and abort, so libFuzzer saves the
 * input as a crash. */
static void fuzz_fatal(const char *what, const void *ptr)
{
  fprintf(stderr, "==lwip-fuzz== ERROR: %s (address %p)\n", what, ptr);
  if (__sanitizer_print_stack_trace) {
    __sanitizer_print_stack_trace();
  }
  abort();
}

/* ------------------------------------------------------------ hash table */

/*
 * Tracking records are stored in two dense arrays, one for init blocks and
 * one for iteration blocks. The hash table maps a block's key to its index
 * in one of them.
 *
 * Keys are pointers XORed with a constant whose top 16 bits are not a valid
 * user-space address prefix. LeakSanitizer scans memory for values that look
 * like pointers. Storing masked pointers means these tables never make a
 * leaked lwIP block look reachable.
 */
#define PTR_MASK      ((uintptr_t)0xC3A5C3A5C3A5C3A5ull)
#define HASH_BITS     18u
#define HASH_SLOTS    (1u << HASH_BITS)
#define HASH_EMPTY    0u
#define HASH_NOT_FOUND UINT32_MAX
#define INIT_FLAG     0x80000000u /* set in a hash value for init blocks */

#define MAX_INIT_BLOCKS 4096u
#define MAX_ITER_BLOCKS 65536u

struct block {
  uintptr_t key; /* masked pointer */
  size_t size;   /* size requested by lwIP */
};

static uintptr_t slot_key[HASH_SLOTS];
static uint32_t slot_val[HASH_SLOTS];

static struct block init_blocks[MAX_INIT_BLOCKS];
static unsigned char *init_copy[MAX_INIT_BLOCKS]; /* contents at snapshot time */
static unsigned char init_dead[MAX_INIT_BLOCKS];  /* freed by lwIP since the snapshot */
static size_t n_init;

static struct block iter_blocks[MAX_ITER_BLOCKS];
static size_t n_iter;

static int snapshot_taken;

static uintptr_t mask_ptr(const void *p)
{
  return (uintptr_t)p ^ PTR_MASK;
}

static void *unmask_key(uintptr_t key)
{
  return (void *)(key ^ PTR_MASK);
}

/*
 * How long a probe run is depends on the addresses malloc() returns, and
 * those differ from one process to the next. If libFuzzer's coverage
 * instrumentation saw these loops, the same input could take a different
 * number of probe steps in another process, and the fuzzer would see that
 * as a change in coverage that has nothing to do with lwIP. The hash table
 * functions are therefore left out of the fuzzer's coverage feedback.
 * AddressSanitizer still checks them, and noinline stops their loops from
 * being inlined into instrumented callers.
 */
#define NO_COVERAGE_FEEDBACK __attribute__((noinline, no_sanitize("coverage")))

/* Fibonacci hashing of the key, dropping the low alignment bits first. */
NO_COVERAGE_FEEDBACK
static uint32_t hash_home(uintptr_t key)
{
  return (uint32_t)(((uint64_t)(key >> 4) * 0x9E3779B97F4A7C15ull) >> (64u - HASH_BITS));
}

/* Returns the slot holding key, or HASH_NOT_FOUND. Linear probing. */
NO_COVERAGE_FEEDBACK
static uint32_t hash_find(uintptr_t key)
{
  uint32_t i = hash_home(key);
  while (slot_key[i] != HASH_EMPTY) {
    if (slot_key[i] == key) {
      return i;
    }
    i = (i + 1u) & (HASH_SLOTS - 1u);
  }
  return HASH_NOT_FOUND;
}

NO_COVERAGE_FEEDBACK
static void hash_insert(uintptr_t key, uint32_t val)
{
  uint32_t i = hash_home(key);
  while (slot_key[i] != HASH_EMPTY) {
    i = (i + 1u) & (HASH_SLOTS - 1u);
  }
  slot_key[i] = key;
  slot_val[i] = val;
}

/*
 * Remove the entry in slot i with backward-shift deletion. Linear probing
 * needs every entry to stay reachable from its home slot without crossing
 * an empty slot. After emptying slot i, later entries of the same probe run
 * are moved back into the gap when their home slot does not lie in the
 * cyclic range (i, j].
 */
NO_COVERAGE_FEEDBACK
static void hash_delete_slot(uint32_t i)
{
  uint32_t j = i;
  for (;;) {
    j = (j + 1u) & (HASH_SLOTS - 1u);
    if (slot_key[j] == HASH_EMPTY) {
      break;
    }
    uint32_t home = hash_home(slot_key[j]);
    int home_in_range = (i <= j) ? (home > i && home <= j) : (home > i || home <= j);
    if (!home_in_range) {
      slot_key[i] = slot_key[j];
      slot_val[i] = slot_val[j];
      i = j;
    }
  }
  slot_key[i] = HASH_EMPTY;
}

/*
 * Remove record idx from a dense array by moving the last record into its
 * place, then fix the hash value of the moved record.
 */
static void dense_remove(struct block *arr, size_t *count, size_t idx, uint32_t flag)
{
  size_t last = *count - 1u;
  if (idx != last) {
    arr[idx] = arr[last];
    uint32_t s = hash_find(arr[idx].key);
    slot_val[s] = flag | (uint32_t)idx;
  }
  *count = last;
}

/* ------------------------------------------------------------ allocator */

/* track
 * Record a new block. Before the snapshot it is an init block, after it an
 * iteration block. */
static void track(const void *p, size_t size)
{
  uintptr_t key = mask_ptr(p);
  if (!snapshot_taken) {
    if (n_init >= MAX_INIT_BLOCKS) {
      fuzz_fatal("harness limit: too many blocks allocated during setup", p);
    }
    init_blocks[n_init].key = key;
    init_blocks[n_init].size = size;
    hash_insert(key, INIT_FLAG | (uint32_t)n_init);
    n_init++;
  } else {
    if (n_iter >= MAX_ITER_BLOCKS) {
      fuzz_fatal("harness limit: too many live blocks in one input", p);
    }
    iter_blocks[n_iter].key = key;
    iter_blocks[n_iter].size = size;
    hash_insert(key, (uint32_t)n_iter);
    n_iter++;
  }
}

void *fuzz_mem_malloc(size_t size)
{
  /* malloc(0) may return NULL, which lwIP would treat as out of memory. */
  void *p = malloc(size ? size : 1u);
  if (p != NULL) {
    track(p, size);
  }
  return p;
}

void *fuzz_mem_calloc(size_t count, size_t size)
{
  if (size != 0u && count > SIZE_MAX / size) {
    return NULL;
  }
  void *p = calloc(count ? count : 1u, size ? size : 1u);
  if (p != NULL) {
    track(p, count * size);
  }
  return p;
}

void fuzz_mem_free(void *ptr)
{
  if (ptr == NULL) {
    return;
  }
  uint32_t s = hash_find(mask_ptr(ptr));
  if (s == HASH_NOT_FOUND) {
    /* Not a live block of ours: either a double free of an iteration block
     * or a pointer that was never allocated. Hand it to the real free() so
     * that AddressSanitizer prints its full report with both stacks. */
    free(ptr);
    return;
  }
  uint32_t val = slot_val[s];
  size_t idx = val & ~INIT_FLAG;

  if ((val & INIT_FLAG) && snapshot_taken) {
    /* An init block must survive so restore can bring it back. Poison it
     * instead: from now until the next restore, any access is reported by
     * AddressSanitizer as use-after-poison, which here means use after
     * free. */
    if (init_dead[idx]) {
      fuzz_fatal("double free of a block that was allocated during stack setup", ptr);
    }
    init_dead[idx] = 1u;
    FUZZ_POISON(ptr, init_blocks[idx].size);
    return;
  }

  /* An iteration block, or any block freed before the snapshot: free it
   * for real and forget it. */
  hash_delete_slot(s);
  if (val & INIT_FLAG) {
    dense_remove(init_blocks, &n_init, idx, INIT_FLAG);
  } else {
    dense_remove(iter_blocks, &n_iter, idx, 0u);
  }
  free(ptr);
}

size_t fuzz_snapshot_live_iter_blocks(void)
{
  return n_iter;
}

/* ------------------------------------------------------------ globals */

/* Start and end of the two sections that hold lwIP's writable globals.
 * The linker defines __start_X and __stop_X for every output section whose
 * name X is a valid C identifier. */
extern unsigned char __start_lwip_data[];
extern unsigned char __stop_lwip_data[];
extern unsigned char __start_lwip_bss[];
extern unsigned char __stop_lwip_bss[];

static unsigned char *data_copy;
static unsigned char *bss_copy;

/*
 * Copy n bytes without AddressSanitizer checks.
 *
 * The sections contain AddressSanitizer redzones between globals. Normal
 * memcpy() is intercepted and checked, so it would report the redzones as
 * overflows. Redzones are only marked in shadow memory, so copying their
 * bytes with unchecked stores is harmless. volatile stops the compiler from
 * turning the loop back into a memcpy() call. The alignment check is off
 * because a section may start on a 4-byte boundary. Under MemorySanitizer
 * this loop is still instrumented, so the initialisation state is copied
 * along with the bytes, which is exactly what a restore needs.
 */
__attribute__((no_sanitize("address", "alignment")))
static void raw_copy(void *dst, const void *src, size_t n)
{
  volatile uint64_t *dw = (volatile uint64_t *)dst;
  const volatile uint64_t *sw = (const volatile uint64_t *)src;
  size_t words = n / 8u;
  for (size_t i = 0; i < words; i++) {
    dw[i] = sw[i];
  }
  volatile unsigned char *db = (volatile unsigned char *)dst + words * 8u;
  const volatile unsigned char *sb = (const volatile unsigned char *)src + words * 8u;
  for (size_t i = 0; i < n % 8u; i++) {
    db[i] = sb[i];
  }
}

/* save_section
 * Allocate a buffer and copy one section into it. The copy buffers are
 * plain malloc() blocks that lwIP never sees. */
/* section_len
 * Length in bytes of a linker section from its start and stop symbols. The
 * subtraction is wrapped here, with both symbols the same parameter type, so
 * that it is the idiom for one section rather than two unrelated pointers. */
static size_t section_len(const unsigned char *start, const unsigned char *stop)
{
  return (size_t)(stop - start);
}

static unsigned char *save_section(const unsigned char *start, const unsigned char *stop)
{
  size_t n = section_len(start, stop);
  unsigned char *copy = malloc(n ? n : 1u);
  if (copy == NULL) {
    fuzz_fatal("out of memory while taking the snapshot", start);
  }
  raw_copy(copy, start, n);
  return copy;
}

void fuzz_snapshot_take(void)
{
  if (snapshot_taken) {
    fuzz_fatal("snapshot taken twice", NULL);
  }
  data_copy = save_section(__start_lwip_data, __stop_lwip_data);
  bss_copy = save_section(__start_lwip_bss, __stop_lwip_bss);
  for (size_t i = 0; i < n_init; i++) {
    size_t size = init_blocks[i].size;
    init_copy[i] = malloc(size ? size : 1u);
    if (init_copy[i] == NULL) {
      fuzz_fatal("out of memory while taking the snapshot", NULL);
    }
    memcpy(init_copy[i], unmask_key(init_blocks[i].key), size);
    init_dead[i] = 0u;
  }
  snapshot_taken = 1;
}

void fuzz_snapshot_restore(void)
{
  /* 1. Free every iteration block that lwIP still holds. */
  for (size_t i = 0; i < n_iter; i++) {
    uint32_t s = hash_find(iter_blocks[i].key);
    if (s == HASH_NOT_FOUND) {
      fuzz_fatal("harness bug: tracked block missing from the hash table", unmask_key(iter_blocks[i].key));
    }
    hash_delete_slot(s);
    free(unmask_key(iter_blocks[i].key));
  }
  n_iter = 0;

  /* 2. Bring every init block back to its snapshot contents. */
  for (size_t i = 0; i < n_init; i++) {
    void *p = unmask_key(init_blocks[i].key);
    if (init_dead[i]) {
      FUZZ_UNPOISON(p, init_blocks[i].size);
      init_dead[i] = 0u;
    }
    memcpy(p, init_copy[i], init_blocks[i].size);
  }

  /* 3. Bring all lwIP globals back. */
  raw_copy(__start_lwip_data, data_copy, section_len(__start_lwip_data, __stop_lwip_data));
  raw_copy(__start_lwip_bss, bss_copy, section_len(__start_lwip_bss, __stop_lwip_bss));
}
