/*
 * Definitions for fuzz_state.h. This file is compiled with
 * fuzz_sections.h force-included, exactly like the lwIP sources, so every
 * variable here is part of the snapshot. Do not add harness bookkeeping
 * here, only state that lwIP reads or writes.
 */
#include "fuzz_state.h"

struct netif fuzz_netif_eth;
struct netif fuzz_netif_dhcp;

/* Start the clock at a non-zero value so that code which treats time 0
 * specially (for example "never sent") is not hit by accident. */
u32_t fuzz_now_ms = 1000;

/* Any non-zero seed works for xorshift32. A fixed seed makes every run
 * reproducible. */
u32_t fuzz_rand_state = 0x2545F491u;

struct tcp_pcb *fuzz_tcp_listen;
struct tcp_pcb *fuzz_tcp_client;
struct udp_pcb *fuzz_udp_server;
struct udp_pcb *fuzz_udp_client;

ip_addr_t fuzz_dns_result;
u8_t fuzz_mdns_search_id;
