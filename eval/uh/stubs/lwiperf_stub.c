/* No-op lwiperf server for building lwIP's own fuzz harness against the NXP
 * fork. NXP's lwiperf.c needs the MCUXpresso SDK and does not compile on a
 * host, so the evaluation leaves it out and links this instead. The harness
 * only starts the server and never uses the returned handle, so the rest of
 * the harness runs unchanged. Only the NXP build of the upstream harness
 * uses this file. */
#include <stddef.h>

void *lwiperf_start_tcp_server_default(void *report_fn, void *report_arg);

void *lwiperf_start_tcp_server_default(void *report_fn, void *report_arg)
{
  (void)report_fn;
  (void)report_arg;
  return NULL;
}
