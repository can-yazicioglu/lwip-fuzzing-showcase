/*
 * lwIP configuration for the fuzzing harness.
 *
 * Every option below is one that the pinned trees know, from
 * src/include/lwip/opt.h, an app's *_opts.h or, for the few options without
 * a default, the sources that use them. scripts/check_lwipopts.sh checks
 * that for every tree and Gate 2 runs it, so a typo cannot silently fall
 * back to a default.
 *
 * The same file is used for upstream lwIP and for the NXP fork. Options that
 * only exist in the NXP fork are guarded by FUZZ_LWIP_NXP, which the build
 * defines for the NXP targets only.
 */
#ifndef FUZZ_LWIPOPTS_H
#define FUZZ_LWIPOPTS_H

#include <stddef.h>

/* ------------------------------------------------------------ system */

/* Single-threaded raw API, like a bare-metal MCU main loop. No RTOS layer,
 * so no sys_arch threads, mailboxes or semaphores are needed. */
#define NO_SYS                          1
#define LWIP_NETCONN                    0
#define LWIP_SOCKET                     0
#define SYS_LIGHTWEIGHT_PROT            0

/* ------------------------------------------------------------ memory */

/*
 * All lwIP memory comes from the harness allocator in src/harness/snapshot.c.
 * MEMP_MEM_MALLOC routes the fixed-size pools (pbufs, pcbs, timeouts, ...)
 * through mem_malloc(), and MEM_CUSTOM_ALLOCATOR routes mem_malloc() to the
 * harness. The harness allocator is a thin layer over the C library
 * malloc(), so every lwIP object becomes its own heap block with
 * AddressSanitizer redzones around it. With lwIP's static pools, an overflow
 * from one pool element into the next would go unnoticed.
 */
#define MEMP_MEM_MALLOC                 1
#define MEM_CUSTOM_ALLOCATOR            1
void *fuzz_mem_malloc(size_t size);
void *fuzz_mem_calloc(size_t count, size_t size);
void fuzz_mem_free(void *ptr);
#define MEM_CUSTOM_MALLOC               fuzz_mem_malloc
#define MEM_CUSTOM_CALLOC               fuzz_mem_calloc
#define MEM_CUSTOM_FREE                 fuzz_mem_free

/* 32-bit alignment, as on the Cortex-M targets this project cares about. */
#define MEM_ALIGNMENT                   4

/* Received frames are handed to lwIP as custom pbufs (PBUF_REF) whose
 * payload is an exactly sized heap buffer, so a read one byte past the end
 * of a frame hits an AddressSanitizer redzone. */
#define LWIP_SUPPORT_CUSTOM_PBUF        1

/* Timeouts: the stack's own cyclic timers plus mDNS, DHCP and ACD one-shot
 * timers. With MEMP_MEM_MALLOC the number is not a hard limit, but lwIP
 * checks it at compile time. */
#define MEMP_NUM_SYS_TIMEOUT            (LWIP_NUM_SYS_TIMEOUT_INTERNAL + 16)

/* Statistics only add counters. Keeping them off keeps the coverage report
 * about protocol logic. */
#define LWIP_STATS                      0

/* ------------------------------------------------------------ link layer */

#define LWIP_ARP                        1
/* Queue outgoing packets while ARP resolution is pending (more state). */
#define ARP_QUEUEING                    1
/* The TCP and UDP clients talk to a peer with a static ARP entry. */
#define ETHARP_SUPPORT_STATIC_ENTRIES   1

/* ------------------------------------------------------------ IPv4 */

#define LWIP_IPV4                       1
#define IP_REASSEMBLY                   1
#define IP_FRAG                         1
#define LWIP_ICMP                       1
#define LWIP_IGMP                       1
#define LWIP_RAW                        0

/* DHCP client with address conflict detection and AutoIP fallback.
 * LWIP_DHCP_DOES_ACD_CHECK is set explicitly because the NXP fork changed
 * its default from LWIP_DHCP to 0. Both builds must use the same value. */
#define LWIP_DHCP                       1
#define LWIP_DHCP_DOES_ACD_CHECK        1
#define LWIP_AUTOIP                     1
#define LWIP_DHCP_AUTOIP_COOP           1

/* ------------------------------------------------------------ IPv6 */

#define LWIP_IPV6                       1
#define LWIP_IPV6_REASS                 1
#define LWIP_IPV6_FRAG                  1
/* Required on 64-bit hosts: ip6_frag.c stores a helper struct with a
 * pointer inside the fragment header, which does not fit in 8 bytes. */
#define IPV6_FRAG_COPYHEADER            1
#define LWIP_IPV6_MLD                   1
#define LWIP_IPV6_AUTOCONFIG            1
#define LWIP_IPV6_DHCP6                 1

#if defined(FUZZ_LWIP_NXP) && FUZZ_LWIP_NXP
/* NXP fork only: stateful DHCPv6 with prefix delegation (which also turns
 * on LWIP_IPV6_DHCP6_STATEFUL) and parsing of Route Information options in
 * Router Advertisements. These are the largest vendor additions to the
 * code that parses network input. */
#define LWIP_IPV6_DHCP6_PD              1
#define LWIP_IPV6_RA_NUM_ROUTE_INFOS    4
#endif

/* ------------------------------------------------------------ transport */

#define LWIP_UDP                        1
#define LWIP_TCP                        1
#define TCP_MSS                         536
#define TCP_SND_BUF                     (12 * TCP_MSS)
#define TCP_SND_QUEUELEN                40
#define MEMP_NUM_TCP_SEG                TCP_SND_QUEUELEN
#define TCP_WND                         (10 * TCP_MSS)
#define TCP_OVERSIZE                    1
/* Optional TCP features, all of which parse TCP options from the peer. */
#define LWIP_WND_SCALE                  1
#define TCP_RCV_SCALE                   2
#define LWIP_TCP_TIMESTAMPS             1
#define LWIP_TCP_SACK_OUT               1
#define LWIP_TCP_KEEPALIVE              1
#define TCP_LISTEN_BACKLOG              1
#define TCP_QUEUE_OOSEQ                 1

/* ------------------------------------------------------------ checksums */

/* Mutated packets almost never carry a valid checksum. With verification
 * on, lwIP would drop them at the first layer and coverage would stay
 * shallow. Outgoing checksums are still generated. IGMP always verifies its
 * checksum (there is no option for it), which is a documented limitation. */
#define CHECKSUM_CHECK_IP               0
#define CHECKSUM_CHECK_UDP              0
#define CHECKSUM_CHECK_TCP              0
#define CHECKSUM_CHECK_ICMP             0
#define CHECKSUM_CHECK_ICMP6            0

/* ------------------------------------------------------------ apps */

#define LWIP_DNS                        1

#define LWIP_MDNS_RESPONDER             1
#define LWIP_MDNS_SEARCH                1
#define MDNS_MAX_SERVICES               2
/* mDNS keeps per-netif state in a netif client data slot and listens for
 * address changes through the extended netif callback. */
#define LWIP_NUM_NETIF_CLIENT_DATA      1
#define LWIP_NETIF_EXT_STATUS_CALLBACK  1

/* ------------------------------------------------------------ debugging */

/* LWIP_DEBUG is deliberately not defined. lwIP tests it with #ifdef, so
 * even "#define LWIP_DEBUG 0" would switch debug output on. */

#endif /* FUZZ_LWIPOPTS_H */
