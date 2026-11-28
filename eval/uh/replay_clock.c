/*
 * The clock of the coverage build of lwIP's own harness (uh-cov), the build
 * eval/measure.py replays the inputs through. eval/build.sh links this file
 * into uh-cov/lwip_fuzz{,2,3} only, with -Wl,--wrap=clock_gettime and
 * -Wl,--wrap=fread. No fuzzing build has it.
 *
 * lwIP's harness takes its time from the unix port's sys_now(), which reads
 * CLOCK_MONOTONIC and adds the delays lwip_fuzz3 reads from its input
 * (contrib/ports/unix/port/sys_arch.c, test/fuzz/fuzz_common.c). Under AFL++
 * the harness sets the stack up once, when the campaign starts, and every
 * input then runs from that state (persistent mode restores a snapshot, and
 * the fork server starts after the setup). So when an input runs, every
 * timer the setup armed is long due, and lwip_fuzz2 and lwip_fuzz3 run them
 * all at their first sys_check_timeouts(). A replay runs each input in a new
 * process right after the setup, where those timers are not due yet, and
 * whether they fire depends on how long the process happens to take before
 * it reads the input. That made the measured coverage depend on the machine
 * (a 1.5 s pause before the input added 764 lines on lwIP's seeds) and
 * differ from what the fuzzer ran.
 *
 * Here the monotonic clock stands still during the setup and moves ahead by
 * REPLAY_JUMP_MS, once, when the harness reads its input file (its only
 * fread). The setup's timers are then due, as in the fuzzing process from
 * two minutes after its start on: DHCP's coarse timer, the longest, runs
 * every 60 s, and from twice that on every timer of the setup takes the same
 * path when it fires. Nothing depends on how fast the machine is any more.
 * Every other clock is passed through. EVAL_REPLAY_JUMP_MS overrides the
 * jump for eval/check_replay_clock.py, which compares the replay with real
 * pauses. The measurement never sets it.
 */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define REPLAY_START_MS 1000000LL
#define REPLAY_JUMP_MS 3600000LL

int __real_clock_gettime(clockid_t clock, struct timespec *ts);
size_t __real_fread(void *ptr, size_t size, size_t n, FILE *stream);
int __wrap_clock_gettime(clockid_t clock, struct timespec *ts);
size_t __wrap_fread(void *ptr, size_t size, size_t n, FILE *stream);

static int input_read;

static long long
jump_ms(void)
{
  const char *value = getenv("EVAL_REPLAY_JUMP_MS");
  if (value == NULL || *value == '\0') {
    return REPLAY_JUMP_MS;
  }
  return strtoll(value, NULL, 10);
}

int
__wrap_clock_gettime(clockid_t clock, struct timespec *ts)
{
  long long ms;
  if (clock != CLOCK_MONOTONIC) {
    return __real_clock_gettime(clock, ts);
  }
  ms = REPLAY_START_MS + (input_read ? jump_ms() : 0);
  ts->tv_sec = (time_t)(ms / 1000);
  ts->tv_nsec = (long)(ms % 1000) * 1000000L;
  return 0;
}

size_t
__wrap_fread(void *ptr, size_t size, size_t n, FILE *stream)
{
  /* The harness reads its input with one fread. A second one would mean
   * the jump is not where this file assumes it is, so the replay stops and
   * measure.py counts the input as not replayed. */
  if (input_read) {
    fprintf(stderr, "replay_clock: unexpected second fread\n");
    abort();
  }
  input_read = 1;
  return __real_fread(ptr, size, n, stream);
}
