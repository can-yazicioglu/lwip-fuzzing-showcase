/*
 * Toolchain smoke test for Gate 1.
 *
 * The smallest useful libFuzzer target. It does real work on the input
 * (a checksum and a branch on the first bytes) so that coverage feedback
 * has something to find, but it never crashes. If this builds with
 * -fsanitize=fuzzer,address and runs cleanly, the compiler, libFuzzer and
 * the ASan runtime all work together.
 */
#include <stddef.h>
#include <stdint.h>

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

/* A volatile sink stops the optimiser from deleting the work below. */
volatile uint32_t hello_sink;

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size)
{
  uint32_t sum = 0;
  for (size_t i = 0; i < size; i++) {
    sum = (sum << 1) ^ data[i];
  }
  /* A small staircase of branches gives libFuzzer coverage to discover. */
  if (size >= 2 && data[0] == 'H' && data[1] == 'i') {
    sum ^= 0x5a5a5a5au;
  }
  hello_sink = sum;
  return 0;
}
