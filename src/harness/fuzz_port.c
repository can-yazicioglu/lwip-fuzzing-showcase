/*
 * The small platform layer lwIP needs in a NO_SYS=1 build: the clock, the
 * random generator and the assertion handler. All three are deterministic
 * so that one input always produces the same execution.
 */
#include <stdio.h>
#include <stdlib.h>

#include "lwip/sys.h"

#include "fuzz_state.h"

/* lwIP's only notion of time. It advances only when the harness says so. */
u32_t sys_now(void)
{
  return fuzz_now_ms;
}

/*
 * xorshift32 (Marsaglia 2003). Not cryptographic, and it does not need to
 * be: it only has to be deterministic and cheap. lwIP uses LWIP_RAND() for
 * ephemeral ports, DNS, DHCP and DHCPv6 transaction ids and MLD delays.
 */
unsigned int fuzz_lwip_rand(void)
{
  u32_t x = fuzz_rand_state;
  x ^= x << 13;
  x ^= x >> 17;
  x ^= x << 5;
  fuzz_rand_state = x;
  return x;
}

/* Called by LWIP_ASSERT (see src/port/include/arch/cc.h). abort() makes
 * libFuzzer and the sanitizers treat the input as a crash. */
void fuzz_lwip_assert_failed(const char *msg, const char *file, int line)
{
  fprintf(stderr, "==lwip-fuzz== LWIP_ASSERT failed: \"%s\" at %s:%d\n", msg, file, line);
  fflush(stderr);
  abort();
}
