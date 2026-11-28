/*
 * Fault-injection self-test for the fuzzing pipeline.
 *
 * This file is NOT part of the shipped harness and is never linked into
 * fuzz_lwip. It is built only with -DFUZZ_SELFTEST=ON (scripts/selftest.sh),
 * in two variants:
 *
 *   selftest_dns_faulty   compiled with -DSELFTEST_FAULT=1, which turns on
 *                         one deliberate off-by-one read
 *   selftest_dns_clean    compiled without it
 *
 * The point is ground truth, the same idea as the Magma benchmark: before
 * trusting "no crash found" from the real harness, show that libFuzzer and
 * AddressSanitizer, built with the same compiler and flags, actually catch a
 * known memory-safety bug quickly, and that the same code without the bug
 * stays silent. This tests the fuzzer and the sanitizer, not the harness or
 * lwIP, whose source is untouched. The routine below is a self-contained copy of
 * the shape of lwIP's DNS name parsing (dns_compare_name in src/core/dns.c):
 * a walk over length-prefixed labels, ending at a zero length byte, with
 * compressed names (the top two bits set) rejected.
 *
 * The input is copied into a heap block of exactly its own length, so the
 * deliberate read one byte past the labels lands in an AddressSanitizer
 * redzone and is reported as a heap-buffer-overflow.
 */

#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

/*
 * A sink the label bytes are folded into, so that reading them is a real
 * side effect the optimiser cannot remove. Without it, at -O1 the read loop
 * below would be dead code and the injected overread would never happen.
 */
volatile uint8_t selftest_dns_sink;

/*
 * Walk the DNS name at buf[0 .. len). Returns the offset just past the name,
 * or -1 on a malformed name. buf points at a block of exactly len bytes.
 */
static int walk_dns_name(const uint8_t *buf, size_t len)
{
  size_t off = 0;

  for (;;) {
    if (off >= len) {
      return -1; /* ran off the end before the terminating zero */
    }
    uint8_t n = buf[off];
    off++;

    if (n == 0u) {
      return (int)off; /* end of the name */
    }
    if ((n & 0xc0u) == 0xc0u) {
      return -1; /* compressed name, rejected like dns_compare_name */
    }

#if defined(SELFTEST_FAULT) && SELFTEST_FAULT
    /*
     * Deliberate off-by-one: the bound should be (off + n > len). Using the
     * label length without the length byte already consumed lets off reach
     * len, so buf[off] below reads one byte past the block. This is the
     * single injected memory-safety bug.
     */
    if (off + n - 1u > len) {
      return -1;
    }
#else
    if (off + n > len) {
      return -1; /* the label does not fit: stop before reading it */
    }
#endif

    /* Read every byte of the label, as a real parser would, folding each
     * into the volatile sink so the reads cannot be optimised away. */
    for (uint8_t i = 0u; i < n; i++) {
      selftest_dns_sink = (uint8_t)(selftest_dns_sink + buf[off + i]);
    }
    off += n;
  }
}

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size)
{
  if (size == 0u) {
    return 0;
  }
  /* Exact-size heap copy, so a one-byte overread hits a redzone. */
  uint8_t *buf = (uint8_t *)malloc(size);
  if (buf == NULL) {
    return 0;
  }
  memcpy(buf, data, size);
  (void)walk_dns_name(buf, size);
  free(buf);
  return 0;
}
