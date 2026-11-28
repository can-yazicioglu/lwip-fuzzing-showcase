/*
 * A main() that runs inputs through LLVMFuzzerTestOneInput without libFuzzer.
 *
 * Used for the llvm-cov coverage build (which must not contain libFuzzer's
 * own instrumentation), for the determinism check and for replaying a
 * crash on a build without the fuzzer runtime.
 *
 * Usage: standalone_main FILE...
 * Each argument is one input file, run in order in the same process.
 *
 * LLVMFuzzerInitialize runs first, as under libFuzzer, so the lwIP boot
 * happens before the first input.
 *
 * Per-input profiles: in the coverage build, if LWIP_FUZZ_PROFILE_DIR is
 * set, the coverage counters are reset before each input and written to
 * LWIP_FUZZ_PROFILE_DIR/input-<index>.profraw after it. Comparing the
 * profiles of the same input run at different positions shows whether the
 * snapshot restore really isolates inputs from each other. The boot is not
 * part of any per-input profile. The profile runtime appends to the current
 * file once more at exit, so after the last input the file name is switched
 * to LWIP_FUZZ_PROFILE_DIR/exit.profraw, which only gets what ran after it.
 *
 * Inputs-only profile: in the coverage build, if LWIP_FUZZ_PROFILE_AFTER_BOOT
 * names a file, the counters are reset once after the boot and written to
 * that file after the last input, so the profile holds every input and not
 * the boot. What runs after it, up to the exit, goes to the same name with
 * ".exit" appended.
 * This gives the same counts as adding up the per-input profiles, in one
 * file, which the evaluation (eval/measure.py) needs for corpora of tens of
 * thousands of inputs.
 *
 * Input list: if LWIP_FUZZ_INPUT_LIST names a file, each of its lines is one
 * more input file, run after the arguments. A corpus that large does not
 * fit on a command line.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int LLVMFuzzerInitialize(int *argc, char ***argv);
int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

/* LLVM profile runtime, present only in the -fprofile-instr-generate build.
 * Weak declarations let the same file link into every other build. */
extern void __llvm_profile_reset_counters(void) __attribute__((weak));
extern void __llvm_profile_set_filename(const char *name) __attribute__((weak));
extern int __llvm_profile_write_file(void) __attribute__((weak));

/* Largest input we accept. The fuzz scripts use -max_len well below this. */
#define MAX_INPUT_BYTES (1u << 20)

static uint8_t buf[MAX_INPUT_BYTES];

/* run_one: runs one input file. Returns 0, or 1 after printing why the file
 * could not be run. */
static int run_one(const char *path, int index, const char *profile_dir, int per_input)
{
  FILE *f = fopen(path, "rb");
  if (f == NULL) {
    fprintf(stderr, "cannot open %s\n", path);
    return 1;
  }
  size_t n = fread(buf, 1, sizeof(buf), f);
  int too_big = !feof(f);
  fclose(f);
  if (too_big) {
    fprintf(stderr, "%s is larger than %u bytes\n", path, MAX_INPUT_BYTES);
    return 1;
  }
  if (per_input) {
    __llvm_profile_reset_counters();
  }
  LLVMFuzzerTestOneInput(buf, n);
  if (per_input) {
    static char profile_path[4096];
    snprintf(profile_path, sizeof(profile_path), "%s/input-%d.profraw", profile_dir, index);
    __llvm_profile_set_filename(profile_path);
    if (__llvm_profile_write_file() != 0) {
      fprintf(stderr, "cannot write %s\n", profile_path);
      return 1;
    }
  }
  return 0;
}

int main(int argc, char **argv)
{
  const char *profile_dir = getenv("LWIP_FUZZ_PROFILE_DIR");
  const char *after_boot = getenv("LWIP_FUZZ_PROFILE_AFTER_BOOT");
  const char *input_list = getenv("LWIP_FUZZ_INPUT_LIST");
  int have_profile = __llvm_profile_reset_counters != NULL && __llvm_profile_set_filename != NULL &&
                     __llvm_profile_write_file != NULL;
  int per_input = profile_dir != NULL && have_profile;
  int inputs_only = after_boot != NULL && have_profile && !per_input;
  static char profile_path[4096];
  static char line[4096];
  int count = 0;

  if (after_boot != NULL && !inputs_only) {
    fprintf(stderr, "LWIP_FUZZ_PROFILE_AFTER_BOOT needs the coverage build and no LWIP_FUZZ_PROFILE_DIR\n");
    return 1;
  }

  LLVMFuzzerInitialize(&argc, &argv);
  if (inputs_only) {
    __llvm_profile_reset_counters();
  }

  for (int i = 1; i < argc; i++) {
    count++;
    if (run_one(argv[i], count, profile_dir, per_input) != 0) {
      return 1;
    }
  }
  if (input_list != NULL) {
    FILE *list = fopen(input_list, "r");
    if (list == NULL) {
      fprintf(stderr, "cannot open the input list %s\n", input_list);
      return 1;
    }
    while (fgets(line, sizeof(line), list) != NULL) {
      size_t len = strlen(line);
      if (len > 0 && line[len - 1] == '\n') {
        line[--len] = '\0';
      } else if (!feof(list)) {
        fprintf(stderr, "a line of %s is longer than %zu bytes\n", input_list, sizeof(line) - 2);
        fclose(list);
        return 1;
      }
      if (len == 0) {
        continue;
      }
      count++;
      if (run_one(line, count, profile_dir, per_input) != 0) {
        fclose(list);
        return 1;
      }
    }
    fclose(list);
  }
  if (inputs_only) {
    __llvm_profile_set_filename(after_boot);
    if (__llvm_profile_write_file() != 0) {
      fprintf(stderr, "cannot write %s\n", after_boot);
      return 1;
    }
    /* What runs from here to the exit goes to a file of its own. */
    __llvm_profile_reset_counters();
    snprintf(profile_path, sizeof(profile_path), "%s.exit", after_boot);
    __llvm_profile_set_filename(profile_path);
  }
  if (per_input) {
    /* Keep the write at exit out of the last input's profile. */
    snprintf(profile_path, sizeof(profile_path), "%s/exit.profraw", profile_dir);
    __llvm_profile_set_filename(profile_path);
  }
  printf("ran %d input(s)\n", count);
  return 0;
}
