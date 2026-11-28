/*
 * lwIP-facing state owned by the harness.
 *
 * Everything declared here is defined in fuzz_state.c, which is compiled
 * with fuzz_sections.h. It therefore lives in the lwip_data and lwip_bss
 * sections and is restored together with lwIP's own globals after every
 * input. The virtual clock and the random generator are part of that state
 * on purpose: lwIP's timers and transaction ids depend on them.
 */
#ifndef FUZZ_STATE_H
#define FUZZ_STATE_H

#include "lwip/netif.h"
#include "lwip/tcp.h"
#include "lwip/udp.h"

/* The two mock Ethernet interfaces. */
extern struct netif fuzz_netif_eth;  /* static IPv4, IPv6, mDNS, DHCPv6 */
extern struct netif fuzz_netif_dhcp; /* DHCPv4 client with ACD and AutoIP */

/* Virtual time in milliseconds, returned by sys_now(). Only the harness
 * moves it forward. */
extern u32_t fuzz_now_ms;

/* State of the deterministic random generator behind LWIP_RAND(). */
extern u32_t fuzz_rand_state;

/* Application endpoints that give the fuzzer something to talk to. */
extern struct tcp_pcb *fuzz_tcp_listen;
extern struct tcp_pcb *fuzz_tcp_client;
extern struct udp_pcb *fuzz_udp_server;
extern struct udp_pcb *fuzz_udp_client;

/* Results written by DNS and mDNS callbacks. */
extern ip_addr_t fuzz_dns_result;
extern u8_t fuzz_mdns_search_id;

#endif /* FUZZ_STATE_H */
