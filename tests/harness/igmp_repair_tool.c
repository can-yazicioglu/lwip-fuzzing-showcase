/*
 * Test driver for the IGMP checksum repair in src/harness/mutator_igmp.c,
 * built with AddressSanitizer and UndefinedBehaviorSanitizer and without
 * libFuzzer. tools/check_mutator.py uses it.
 *
 *   igmp_repair_tool IN OUT     repair the input file IN, write OUT, print
 *                               the number of IGMP messages repaired
 *   igmp_repair_tool --stress N run the repair over N random inputs of
 *                               random length (0 to 2048 bytes, many of them
 *                               shaped like IGMP records), so a sanitizer
 *                               report shows any out-of-bounds access
 *
 * A bug in the mutator would surface during fuzzing as a crash that looks
 * like a crash of lwIP, so the repair is checked on its own first.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "mutator_igmp.h"

#define MAX_INPUT 8192u

/* mutator_igmp.c calls libFuzzer's LLVMFuzzerMutate, which this tool does
 * not link. The tool never mutates, so a stand-in that changes nothing
 * keeps the link complete. */
size_t LLVMFuzzerMutate(uint8_t *data, size_t size, size_t max_size);
size_t LLVMFuzzerCustomMutator(uint8_t *data, size_t size, size_t max_size, unsigned int seed);
size_t LLVMFuzzerMutate(uint8_t *data, size_t size, size_t max_size)
{
  (void)data;
  (void)max_size;
  return size;
}

static uint64_t rng_state = 0x9E3779B97F4A7C15u;

/* xorshift64: a fixed sequence, so a failure can be replayed. */
static uint64_t next_random(void)
{
  rng_state ^= rng_state << 13;
  rng_state ^= rng_state >> 7;
  rng_state ^= rng_state << 17;
  return rng_state;
}

/* Fills buf with random bytes, then often turns the start of each record
 * into a plausible IGMP frame header, so the repair's inner checks run with
 * every kind of length, layout and header length. */
static size_t random_input(uint8_t *buf)
{
  size_t size = (size_t)(next_random() % 2049u);
  for (size_t i = 0; i < size; i++) {
    buf[i] = (uint8_t)next_random();
  }
  size_t pos = 0;
  while (size - pos > 6u && (next_random() & 7u) != 0u) {
    size_t len = (size_t)(next_random() % 160u);
    buf[pos + 4] = (uint8_t)((next_random() & 0xF8u) | ((len >> 8) & 0x07u));
    buf[pos + 5] = (uint8_t)len;
    pos += 6u;
    if (len >= 24u && size - pos >= len) {
      /* Ethernet type IPv4, a header length of 5 to 8 words (sometimes
       * any), an IPv4 total length that usually fits the frame, usually no
       * fragment bits, and protocol IGMP. */
      buf[pos + 12] = 0x08;
      buf[pos + 13] = 0x00;
      unsigned ihl = (next_random() & 3u) != 0u ? 5u + (unsigned)(next_random() % 4u)
                                                : (unsigned)(next_random() & 0x0Fu);
      buf[pos + 14] = (uint8_t)(0x40u | ihl);
      size_t total = (size_t)(next_random() % (len - 14u + 5u));
      buf[pos + 16] = (uint8_t)(total >> 8);
      buf[pos + 17] = (uint8_t)total;
      if ((next_random() & 3u) != 0u) {
        buf[pos + 20] &= 0xC0u;
        buf[pos + 21] = 0;
      }
      buf[pos + 23] = 2;
    }
    pos += len < size - pos ? len : size - pos;
  }
  return size;
}

static int stress(unsigned long rounds)
{
  /* Each input gets its own heap block of exactly its size, so a read or
   * write one byte past the end is caught. */
  uint8_t *scratch = malloc(2048u);
  if (scratch == NULL) {
    return 1;
  }
  size_t repaired = 0;
  for (unsigned long r = 0; r < rounds; r++) {
    size_t size = random_input(scratch);
    uint8_t *exact = malloc(size > 0u ? size : 1u);
    if (exact == NULL) {
      free(scratch);
      return 1;
    }
    memcpy(exact, scratch, size);
    repaired += igmp_repair_input(exact, size);
    /* The mutator entry point as libFuzzer calls it, with a random seed,
     * which decides whether this mutation is repaired. */
    if (LLVMFuzzerCustomMutator(exact, size, size, (unsigned int)next_random()) != size) {
      fprintf(stderr, "the custom mutator changed the size of an input\n");
      free(exact);
      free(scratch);
      return 1;
    }
    free(exact);
  }
  free(scratch);
  printf("stress: %lu random inputs, %zu IGMP messages repaired, no sanitizer report\n", rounds,
         repaired);
  return 0;
}

static int repair_file(const char *in_path, const char *out_path)
{
  static uint8_t buf[MAX_INPUT + 1u];
  FILE *in = fopen(in_path, "rb");
  if (in == NULL) {
    perror(in_path);
    return 1;
  }
  size_t size = fread(buf, 1, sizeof buf, in);
  fclose(in);
  if (size > MAX_INPUT) {
    fprintf(stderr, "%s is larger than %u bytes\n", in_path, MAX_INPUT);
    return 1;
  }
  size_t repaired = igmp_repair_input(buf, size);
  FILE *out = fopen(out_path, "wb");
  if (out == NULL) {
    perror(out_path);
    return 1;
  }
  if (fwrite(buf, 1, size, out) != size || fclose(out) != 0) {
    fprintf(stderr, "cannot write %s\n", out_path);
    return 1;
  }
  printf("%zu\n", repaired);
  return 0;
}

int main(int argc, char **argv)
{
  if (argc == 3 && strcmp(argv[1], "--stress") == 0) {
    char *end = NULL;
    unsigned long rounds = strtoul(argv[2], &end, 10);
    if (end == argv[2] || *end != '\0' || rounds == 0u) {
      fprintf(stderr, "--stress needs a whole number above 0\n");
      return 2;
    }
    return stress(rounds);
  }
  if (argc == 3) {
    return repair_file(argv[1], argv[2]);
  }
  fprintf(stderr, "usage: %s IN OUT | --stress N\n", argv[0]);
  return 2;
}
