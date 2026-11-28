/*
 * Minimal lwIP architecture header for the host fuzzing build.
 *
 * lwIP asks each port for a few compiler and platform definitions in
 * arch/cc.h (see src/include/lwip/arch.h in the pinned sources). The unix
 * port in contrib/ports/unix has one too, but it pulls in threads and real
 * time. The fuzzing harness needs neither, so this file only provides what
 * a single-threaded, bare-metal style (NO_SYS=1) build requires.
 */
#ifndef FUZZ_ARCH_CC_H
#define FUZZ_ARCH_CC_H

#include <stdio.h>
#include <stdlib.h>

/* Use the C library's errno values and struct timeval from the host. */
#define LWIP_ERRNO_STDINCLUDE 1
#define LWIP_TIMEVAL_PRIVATE  0
#include <sys/time.h>

/* Debug and diagnostic output goes to stdout. */
#define LWIP_PLATFORM_DIAG(x) do { printf x; } while (0)

/*
 * A failed LWIP_ASSERT means an internal invariant of the stack was broken.
 * The harness turns it into abort() so that libFuzzer records the input as a
 * crash. fuzz_lwip_assert_failed() prints the message first and lives in
 * src/harness/fuzz_port.c.
 */
void fuzz_lwip_assert_failed(const char *msg, const char *file, int line);
#define LWIP_PLATFORM_ASSERT(x) fuzz_lwip_assert_failed((x), __FILE__, __LINE__)

/*
 * lwIP uses LWIP_RAND() for TCP and UDP ephemeral ports, DNS and DHCP
 * transaction ids and MLD delays. The harness supplies a deterministic
 * generator so that every run of the same input behaves the same.
 */
unsigned int fuzz_lwip_rand(void);
#define LWIP_RAND() (fuzz_lwip_rand())

/* NO_SYS=1 with SYS_LIGHTWEIGHT_PROT=0 never uses this type, but sys.h needs it. */
typedef int sys_prot_t;

#endif /* FUZZ_ARCH_CC_H */
