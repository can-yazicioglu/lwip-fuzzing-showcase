/*
 * libFuzzer entry point for the lwIP TCP/IP stack.
 *
 * The harness boots lwIP once with two mock Ethernet interfaces and a few
 * applications, takes a snapshot of the whole stack state (snapshot.c), and
 * then, for every fuzz input:
 *
 *   1. splits the input into Ethernet frames with time offsets,
 *   2. moves a virtual clock forward and runs lwIP's timers,
 *   3. injects each frame through ethernet_input(), the real receive path,
 *   4. lets the applications answer with bytes taken from the same input,
 *   5. restores the snapshot, so the next input starts from the same state.
 *
 * Input format (docs/harness.md has the full description):
 *
 *   input  := record*
 *   record := delay:u32be  len_flags:u16be  frame:u8[len]
 *
 *   delay      milliseconds to advance the clock before the frame
 *   len_flags  bits 0..10  frame length (capped at 1514 and at the bytes left)
 *              bits 11..14 pbuf chain layout (0 = one pbuf, see chunk_sizes)
 *              bit  15     0 = interface "fz", 1 = interface "dh" (DHCP)
 *
 * This is the record layout of lwIP's own AFL harness in multi-packet mode
 * with time offsets (test/fuzz/fuzz_common.c, LWIP_FUZZ_MULTIPACKET_TIME),
 * which ignores bits 11..15. So an input written for that harness means the
 * same frames here. The applications also follow that harness: whenever a
 * TCP or UDP endpoint receives data, it takes "len:u16be data:u8[len]" from
 * the rest of the input and sends it back (len 0 closes a TCP connection).
 * This code is written from scratch for libFuzzer. Only the input layout and
 * the addresses are taken from the lwIP harness.
 */
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "lwip/dhcp.h"
#include "lwip/dhcp6.h"
#include "lwip/dns.h"
#include "lwip/etharp.h"
#include "lwip/ethip6.h"
#include "lwip/init.h"
#include "lwip/ip_addr.h"
#include "lwip/netif.h"
#include "lwip/pbuf.h"
#include "lwip/tcp.h"
#include "lwip/timeouts.h"
#include "lwip/udp.h"
#include "lwip/apps/mdns.h"
#include "netif/ethernet.h"

#include "fuzz_state.h"
#include "snapshot.h"

int LLVMFuzzerInitialize(int *argc, char ***argv);
int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

/* ------------------------------------------------------------ limits */

#define RECORD_HEADER_LEN  6u        /* u32 delay + u16 len_flags */
#define FRAME_LEN_MASK     0x07FFu
#define FRAME_MAX_LEN      1514u     /* Ethernet frame without FCS */
#define CHUNK_SHIFT        11u
#define CHUNK_MASK         0x0Fu
#define NETIF_SELECT_BIT   0x8000u

/* Bounded work per input keeps the fuzzer fast. 64 frames is plenty for a
 * TCP handshake, data, fragments and timer interactions. */
#define MAX_FRAMES_PER_INPUT 64u

/* lwIP compares times with TIME_LESS_THAN, which only works for differences
 * below 2^31 ms. A single step is capped at 2^24 ms (about 4.7 hours), which
 * still reaches TCP keepalive (2 hours) and every other lwIP timer. */
#define MAX_DELAY_MS       (1u << 24)

/* Boot time before the snapshot, so that mDNS probing, IPv6 duplicate
 * address detection and the first DHCP retries have happened. */
#define BOOT_MS            10000u
#define BOOT_STEP_MS       100u

/* Largest application payloads, from the lwIP harness: 65535 minus the
 * minimal IPv4 and TCP (or UDP) headers. */
#define TCP_APP_MAX        65495u
#define UDP_APP_MAX        65507u

#define APP_PORT_TCP       80u
#define APP_PORT_UDP       161u

/*
 * pbuf chain layouts. Selector 0 delivers the frame as one pbuf, as a
 * driver with large receive buffers would. Selector k > 0 splits it into
 * pbufs of chunk_sizes[k] bytes (the last one shorter), as a driver with
 * small buffers or a zero-copy DMA ring would. Several sizes cut just
 * inside or just after common header boundaries: 14 Ethernet, 34 Ethernet
 * plus IPv4, 42 plus UDP, 54 plus TCP or plus IPv6, 62 plus IPv6 and UDP.
 * Parsers that assume a header is contiguous in the first pbuf are exactly
 * the kind of bug this is meant to expose.
 */
static const u16_t chunk_sizes[16] = {
  0, 1, 8, 14, 20, 34, 40, 42, 54, 60, 62, 64, 128, 256, 512, 1024
};

/* ------------------------------------------------------------ input reader */

/* Unread part of the current input. Harness bookkeeping, not lwIP state. */
static const uint8_t *in_ptr;
static size_t in_left;

static u32_t take_be32(void)
{
  u32_t v = ((u32_t)in_ptr[0] << 24) | ((u32_t)in_ptr[1] << 16) |
            ((u32_t)in_ptr[2] << 8) | (u32_t)in_ptr[3];
  in_ptr += 4;
  in_left -= 4;
  return v;
}

static u16_t take_be16(void)
{
  u16_t v = (u16_t)(((u16_t)in_ptr[0] << 8) | in_ptr[1]);
  in_ptr += 2;
  in_left -= 2;
  return v;
}

/*
 * take_app_payload
 * Read "len:u16be data:u8[len]" for an application reply. len is capped at
 * max and at the bytes left. Returns 0 when fewer than 3 bytes are left,
 * which means the input has nothing more to say (same rule as the lwIP
 * harness, which requires more than sizeof(u16_t) bytes).
 */
static int take_app_payload(const u8_t **data, u16_t *len, u16_t max)
{
  if (in_left <= 2u) {
    return 0;
  }
  u16_t n = take_be16();
  if (n > max) {
    n = max;
  }
  if (n > in_left) {
    n = (u16_t)in_left;
  }
  *data = in_ptr;
  *len = n;
  in_ptr += n;
  in_left -= n;
  return 1;
}

/* ------------------------------------------------------------ pcap trace */

/*
 * Optional packet trace for debugging and for the seed generator. When the
 * environment variable LWIP_FUZZ_PCAP names a file, every frame the harness
 * injects and every frame lwIP sends is written to it in classic pcap
 * format (Ethernet link type), stamped with the virtual clock. Off during
 * normal fuzzing.
 */
static FILE *pcap_file;

static void pcap_put32(u32_t v)
{
  /* pcap headers are written in host byte order, which readers detect
   * from the magic number. */
  fwrite(&v, sizeof(v), 1, pcap_file);
}

static void pcap_open(const char *path)
{
  pcap_file = fopen(path, "wb");
  if (pcap_file == NULL) {
    return;
  }
  pcap_put32(0xa1b2c3d4u);      /* magic, microsecond timestamps */
  pcap_put32(2u | (4u << 16));  /* version 2.4 (two u16 fields) */
  pcap_put32(0);                /* time zone offset */
  pcap_put32(0);                /* timestamp accuracy */
  pcap_put32(65535u);           /* snapshot length */
  pcap_put32(1u);               /* link type 1, Ethernet */
}

/* pcap_write
 * Write one frame made of a pbuf chain, or of a flat buffer when p is NULL. */
static void pcap_write(const struct pbuf *p, const u8_t *flat, u16_t flat_len)
{
  if (pcap_file == NULL) {
    return;
  }
  u32_t len = (p != NULL) ? p->tot_len : flat_len;
  pcap_put32(fuzz_now_ms / 1000u);
  pcap_put32((fuzz_now_ms % 1000u) * 1000u);
  pcap_put32(len);
  pcap_put32(len);
  if (p != NULL) {
    for (const struct pbuf *q = p; q != NULL; q = q->next) {
      fwrite(q->payload, 1, q->len, pcap_file);
    }
  } else {
    fwrite(flat, 1, flat_len, pcap_file);
  }
  fflush(pcap_file);
}

/* ------------------------------------------------------------ mock netif */

/* Frames sent by lwIP are dropped (after the optional trace). The harness
 * only cares about the receive side, but the transmit path still runs up to
 * this point. p cannot be const: this matches the netif linkoutput function
 * pointer type, which takes a non-const pbuf. */
/* cppcheck-suppress constParameterCallback */
static err_t fuzz_linkoutput(struct netif *netif, struct pbuf *p)
{
  LWIP_UNUSED_ARG(netif);
  pcap_write(p, NULL, 0);
  return ERR_OK;
}

/* Common setup for both interfaces. The MAC addresses match the lwIP AFL
 * harness, so its sample inputs address this harness too. */
static void netif_setup_common(struct netif *netif, u8_t last_mac_byte)
{
  netif->output = etharp_output;
  netif->linkoutput = fuzz_linkoutput;
  netif->mtu = 1500;
  netif->hwaddr_len = ETH_HWADDR_LEN;
  netif->hwaddr[0] = 0x00;
  netif->hwaddr[1] = 0x23;
  netif->hwaddr[2] = 0xC1;
  netif->hwaddr[3] = 0xDE;
  netif->hwaddr[4] = 0xD0;
  netif->hwaddr[5] = last_mac_byte;
  netif->flags = NETIF_FLAG_BROADCAST | NETIF_FLAG_ETHARP | NETIF_FLAG_ETHERNET | NETIF_FLAG_IGMP;
}

static err_t fuzz_netif_eth_init(struct netif *netif)
{
  netif->name[0] = 'f';
  netif->name[1] = 'z';
  netif_setup_common(netif, 0x0D);
  netif->output_ip6 = ethip6_output;
  netif->flags |= NETIF_FLAG_MLD6;
  return ERR_OK;
}

static err_t fuzz_netif_dhcp_init(struct netif *netif)
{
  netif->name[0] = 'd';
  netif->name[1] = 'h';
  netif_setup_common(netif, 0x0E);
  return ERR_OK;
}

/* ------------------------------------------------------------ rx pbufs */

/*
 * A received frame segment. The payload is the last member and the block is
 * allocated with exactly the payload size, so reading even one byte past the
 * segment lands in an AddressSanitizer redzone. lwIP sees a PBUF_REF custom
 * pbuf, the same kind a zero-copy Ethernet driver passes in.
 */
struct rx_segment {
  struct pbuf_custom pc; /* must be first: lwIP frees through &pc.pbuf */
  u8_t data[];
};

static void rx_segment_free(struct pbuf *p)
{
  fuzz_mem_free(p);
}

static struct pbuf *make_rx_chain(const u8_t *frame, u16_t len, unsigned layout)
{
  u16_t chunk = chunk_sizes[layout & CHUNK_MASK];
  if (chunk == 0u || chunk > len) {
    chunk = len;
  }
  struct pbuf *head = NULL;
  for (u16_t off = 0; off < len;) {
    u16_t seg = (u16_t)LWIP_MIN(chunk, (u16_t)(len - off));
    struct rx_segment *rx = fuzz_mem_malloc(offsetof(struct rx_segment, data) + seg);
    if (rx == NULL) {
      if (head != NULL) {
        pbuf_free(head);
      }
      return NULL;
    }
    memcpy(rx->data, frame + off, seg);
    rx->pc.custom_free_function = rx_segment_free;
    struct pbuf *q = pbuf_alloced_custom(PBUF_RAW, seg, PBUF_REF, &rx->pc, rx->data, seg);
    LWIP_ASSERT("pbuf_alloced_custom failed", q != NULL);
    if (head == NULL) {
      head = q;
    } else {
      pbuf_cat(head, q);
    }
    off = (u16_t)(off + seg);
  }
  return head;
}

/* ------------------------------------------------------------ applications */

/* tcp_app_reply
 * Send the next application payload from the input, or close on length 0.
 * Returns the error of tcp_close() so a caller knows whether pcb is gone. */
static err_t tcp_app_reply(struct tcp_pcb *pcb)
{
  const u8_t *data;
  u16_t len;
  if (!take_app_payload(&data, &len, TCP_APP_MAX)) {
    return ERR_OK;
  }
  if (len == 0u) {
    return tcp_close(pcb);
  }
  /* ERR_MEM (send buffer full) is a normal outcome and is ignored. */
  if (tcp_write(pcb, data, len, TCP_WRITE_FLAG_COPY) == ERR_OK) {
    tcp_output(pcb);
  }
  return ERR_OK;
}

static err_t tcp_app_recv(void *arg, struct tcp_pcb *pcb, struct pbuf *p, err_t err)
{
  LWIP_UNUSED_ARG(arg);
  LWIP_UNUSED_ARG(err);
  if (p == NULL) {
    /* The peer closed its side. Close ours too. */
    tcp_close(pcb);
    return ERR_OK;
  }
  tcp_recved(pcb, p->tot_len);
  pbuf_free(p);
  tcp_app_reply(pcb);
  return ERR_OK;
}

static void tcp_app_err(void *arg, err_t err)
{
  /* lwIP has already freed the pcb. arg points at our reference to it. */
  LWIP_UNUSED_ARG(err);
  if (arg != NULL) {
    *(struct tcp_pcb **)arg = NULL;
  }
}

static err_t tcp_app_accept(void *arg, struct tcp_pcb *pcb, err_t err)
{
  LWIP_UNUSED_ARG(arg);
  if (err != ERR_OK || pcb == NULL) {
    return ERR_VAL;
  }
  tcp_arg(pcb, NULL);
  tcp_recv(pcb, tcp_app_recv);
  tcp_err(pcb, tcp_app_err);
  return ERR_OK;
}

static err_t tcp_app_connected(void *arg, struct tcp_pcb *pcb, err_t err)
{
  LWIP_UNUSED_ARG(arg);
  LWIP_UNUSED_ARG(err);
  tcp_app_reply(pcb);
  return ERR_OK;
}

/* udp_app_reply
 * Send the next application payload from the input. dst == NULL means the
 * pcb is connected, so udp_send() is used. */
static void udp_app_reply(struct udp_pcb *pcb, const ip_addr_t *dst, u16_t port)
{
  const u8_t *data;
  u16_t len;
  if (!take_app_payload(&data, &len, UDP_APP_MAX) || len == 0u) {
    return;
  }
  struct pbuf *q = pbuf_alloc(PBUF_TRANSPORT, len, PBUF_RAM);
  if (q == NULL) {
    return;
  }
  pbuf_take(q, data, len);
  if (dst == NULL) {
    udp_send(pcb, q);
  } else {
    udp_sendto(pcb, q, dst, port);
  }
  pbuf_free(q);
}

static void udp_server_recv(void *arg, struct udp_pcb *pcb, struct pbuf *p,
                            const ip_addr_t *addr, u16_t port)
{
  LWIP_UNUSED_ARG(arg);
  pbuf_free(p);
  udp_app_reply(pcb, addr, port);
}

static void udp_client_recv(void *arg, struct udp_pcb *pcb, struct pbuf *p,
                            const ip_addr_t *addr, u16_t port)
{
  LWIP_UNUSED_ARG(arg);
  LWIP_UNUSED_ARG(addr);
  LWIP_UNUSED_ARG(port);
  pbuf_free(p);
  udp_app_reply(pcb, NULL, 0);
}

static void dns_found(const char *name, const ip_addr_t *ipaddr, void *arg)
{
  LWIP_UNUSED_ARG(name);
  LWIP_UNUSED_ARG(arg);
  if (ipaddr != NULL) {
    ip_addr_copy(fuzz_dns_result, *ipaddr);
  }
}

static void mdns_txt(struct mdns_service *service, void *userdata)
{
  LWIP_UNUSED_ARG(userdata);
  static const char txt[] = "path=/";
  mdns_resp_add_service_txtitem(service, txt, (u8_t)(sizeof(txt) - 1u));
}

static void mdns_search_result(struct mdns_answer *answer, const char *varpart,
                               int varlen, int flags, void *arg)
{
  LWIP_UNUSED_ARG(answer);
  LWIP_UNUSED_ARG(varpart);
  LWIP_UNUSED_ARG(varlen);
  LWIP_UNUSED_ARG(flags);
  LWIP_UNUSED_ARG(arg);
}

/* ------------------------------------------------------------ boot */

static void advance_clock(u32_t ms)
{
  fuzz_now_ms += ms;
  sys_check_timeouts();
}

/* Addresses of the peer host that the TCP and UDP clients talk to, and of
 * the gateway (also the IPv4 DNS server). The interface and peer addresses
 * are those of the lwIP AFL harness. docs/harness.md lists all of them. */
#define PEER_IP4(a)        IP4_ADDR((a), 172, 30, 115, 37)
#define GATEWAY_IP4(a)     IP4_ADDR((a), 172, 30, 115, 1)

/* boot_interfaces
 * Bring up both interfaces and the address configuration clients. */
static void boot_interfaces(void)
{
  ip4_addr_t addr, mask, gw;

  /* Interface "fz": static IPv4 address, IPv6 link-local address. */
  IP4_ADDR(&addr, 172, 30, 115, 84);
  IP4_ADDR(&mask, 255, 255, 255, 0);
  GATEWAY_IP4(&gw);
  netif_add(&fuzz_netif_eth, &addr, &mask, &gw, NULL, fuzz_netif_eth_init, ethernet_input);
  netif_create_ip6_linklocal_address(&fuzz_netif_eth, 1);
  netif_set_default(&fuzz_netif_eth);
  netif_set_up(&fuzz_netif_eth);
  netif_set_link_up(&fuzz_netif_eth);

  /* Interface "dh": no address, DHCP client. */
  netif_add(&fuzz_netif_dhcp, IP4_ADDR_ANY4, IP4_ADDR_ANY4, IP4_ADDR_ANY4, NULL,
            fuzz_netif_dhcp_init, ethernet_input);
  netif_set_up(&fuzz_netif_dhcp);
  netif_set_link_up(&fuzz_netif_dhcp);
  dhcp_start(&fuzz_netif_dhcp);

  /* DHCPv6 on "fz". It starts when a Router Advertisement asks for it. The
   * NXP fork adds a stateful client, upstream only has the stateless one. */
#if defined(FUZZ_LWIP_NXP) && FUZZ_LWIP_NXP
  dhcp6_enable(&fuzz_netif_eth);
#else
  dhcp6_enable_stateless(&fuzz_netif_eth);
#endif
}

/* boot_servers
 * Everything that waits for traffic: TCP and UDP servers and mDNS. */
static void boot_servers(void)
{
  fuzz_tcp_listen = tcp_new_ip_type(IPADDR_TYPE_ANY);
  LWIP_ASSERT("tcp_new failed", fuzz_tcp_listen != NULL);
  tcp_bind(fuzz_tcp_listen, IP_ANY_TYPE, APP_PORT_TCP);
  fuzz_tcp_listen = tcp_listen(fuzz_tcp_listen);
  LWIP_ASSERT("tcp_listen failed", fuzz_tcp_listen != NULL);
  tcp_accept(fuzz_tcp_listen, tcp_app_accept);

  fuzz_udp_server = udp_new_ip_type(IPADDR_TYPE_ANY);
  LWIP_ASSERT("udp_new failed", fuzz_udp_server != NULL);
  udp_bind(fuzz_udp_server, IP_ANY_TYPE, APP_PORT_UDP);
  udp_recv(fuzz_udp_server, udp_server_recv, NULL);

  /* mDNS responder with one service, plus one active service search so
   * that answers from other hosts are parsed too. */
  mdns_resp_init();
  mdns_resp_add_netif(&fuzz_netif_eth, "lwipfuzz");
  mdns_resp_add_service(&fuzz_netif_eth, "fuzzsvc", "_http", DNSSD_PROTO_TCP, APP_PORT_TCP,
                        mdns_txt, NULL);
  mdns_search_service(NULL, "_ipp", DNSSD_PROTO_TCP, &fuzz_netif_eth, mdns_search_result,
                      NULL, &fuzz_mdns_search_id);
}

/* boot_clients
 * Everything that starts a conversation. Called at the end of the boot, so
 * that the snapshot holds requests that were just sent and that an input can
 * answer before any retry timer runs out: a TCP connection in SYN_SENT, a
 * UDP datagram, and an A and an AAAA query waiting for the gateway's ARP
 * reply. */
static void boot_clients(void)
{
  ip4_addr_t peer, gw;
  ip_addr_t peer_any, dns_v4, dns_v6;
  static struct eth_addr peer_mac = ETH_ADDR(0x28, 0x00, 0x00, 0x22, 0x2b, 0x38);

  /* Static ARP entry for the peer, so client traffic leaves immediately.
   * The gateway has no static entry, so its ARP exchange is fuzzed too. */
  PEER_IP4(&peer);
  etharp_add_static_entry(&peer, &peer_mac);
  ip_addr_copy_from_ip4(peer_any, peer);

  fuzz_tcp_client = tcp_new_ip_type(IPADDR_TYPE_ANY);
  LWIP_ASSERT("tcp_new failed", fuzz_tcp_client != NULL);
  tcp_arg(fuzz_tcp_client, &fuzz_tcp_client);
  tcp_recv(fuzz_tcp_client, tcp_app_recv);
  tcp_err(fuzz_tcp_client, tcp_app_err);
  tcp_connect(fuzz_tcp_client, &peer_any, APP_PORT_TCP, tcp_app_connected);

  fuzz_udp_client = udp_new_ip_type(IPADDR_TYPE_ANY);
  LWIP_ASSERT("udp_new failed", fuzz_udp_client != NULL);
  udp_connect(fuzz_udp_client, &peer_any, APP_PORT_UDP);
  udp_recv(fuzz_udp_client, udp_client_recv, NULL);
  /* One datagram from the client, so that its local port shows up in a
   * packet trace and seeds can address it. */
  struct pbuf *hello = pbuf_alloc(PBUF_TRANSPORT, 5, PBUF_RAM);
  LWIP_ASSERT("pbuf_alloc failed", hello != NULL);
  pbuf_take(hello, "hello", 5);
  udp_send(fuzz_udp_client, hello);
  pbuf_free(hello);

  /* DNS: server 0 is the gateway, server 1 a link-local IPv6 router that
   * lwIP falls back to when server 0 does not answer. */
  GATEWAY_IP4(&gw);
  ip_addr_copy_from_ip4(dns_v4, gw);
  dns_setserver(0, &dns_v4);
  IP_ADDR6(&dns_v6, PP_HTONL(0xfe800000ul), 0, 0, PP_HTONL(0x00000001ul));
  ip6_addr_assign_zone(ip_2_ip6(&dns_v6), IP6_UNICAST, &fuzz_netif_eth);
  dns_setserver(1, &dns_v6);
  dns_gethostbyname("fuzz.lwip.example", &fuzz_dns_result, dns_found, NULL);
  dns_gethostbyname_addrtype("fuzz6.lwip.example", &fuzz_dns_result, dns_found, NULL,
                             LWIP_DNS_ADDRTYPE_IPV6);
}

static void stack_boot(void)
{
  lwip_init();
  boot_interfaces();
  boot_servers();
  /* Let the timers run, so that mDNS probing and announcing, IPv6 duplicate
   * address detection, router solicitation and the first DHCP retries are
   * over before the snapshot. */
  for (u32_t t = 0; t < BOOT_MS; t += BOOT_STEP_MS) {
    advance_clock(BOOT_STEP_MS);
  }
  boot_clients();
}

/* ------------------------------------------------------------ entry point */

/* Optional leak audit, enabled with LWIP_FUZZ_LEAK_AUDIT=1 (see docs). */
extern int __lsan_do_recoverable_leak_check(void) __attribute__((weak));

static void run_records(void)
{
  unsigned frames = 0;
  while (in_left > RECORD_HEADER_LEN && frames < MAX_FRAMES_PER_INPUT) {
    u32_t delay = take_be32();
    u16_t len_flags = take_be16();
    u16_t len = (u16_t)(len_flags & FRAME_LEN_MASK);
    len = (u16_t)LWIP_MIN(len, FRAME_MAX_LEN);
    if (len > in_left) {
      len = (u16_t)in_left;
    }
    if (len == 0u) {
      continue;
    }
    struct netif *netif = (len_flags & NETIF_SELECT_BIT) ? &fuzz_netif_dhcp : &fuzz_netif_eth;
    const u8_t *frame = in_ptr;
    in_ptr += len;
    in_left -= len;

    advance_clock(delay % (MAX_DELAY_MS + 1u));
    pcap_write(NULL, frame, len);
    struct pbuf *p = make_rx_chain(frame, len, (len_flags >> CHUNK_SHIFT) & CHUNK_MASK);
    if (p != NULL && netif->input(p, netif) != ERR_OK) {
      pbuf_free(p);
    }
    sys_check_timeouts();
    frames++;
  }
}

static int booted;
static int leak_audit;

/* harness_init
 * Boot lwIP and take the snapshot that every input starts from. */
static void harness_init(void)
{
  const char *audit = getenv("LWIP_FUZZ_LEAK_AUDIT");
  const char *pcap = getenv("LWIP_FUZZ_PCAP");
  leak_audit = audit != NULL && audit[0] == '1';
  if (pcap != NULL && pcap[0] != '\0') {
    pcap_open(pcap);
  }
  stack_boot();
  fuzz_snapshot_take();
  booted = 1;
}

/* libFuzzer calls this once before the first input, so the boot is not
 * counted as coverage of whichever input happens to run first. */
int LLVMFuzzerInitialize(int *argc, char ***argv)
{
  LWIP_UNUSED_ARG(argc);
  LWIP_UNUSED_ARG(argv);
  if (!booted) {
    harness_init();
  }
  return 0;
}

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size)
{
  /* Fallback for drivers that do not call LLVMFuzzerInitialize. */
  if (!booted) {
    harness_init();
  }

  in_ptr = data;
  in_left = size;
  run_records();

  if (leak_audit && __lsan_do_recoverable_leak_check != NULL &&
      __lsan_do_recoverable_leak_check() != 0) {
    abort();
  }
#if defined(FUZZ_SELFTEST_NO_RESTORE) && FUZZ_SELFTEST_NO_RESTORE
  /* Test-only build (scripts/selftest.sh), never shipped: keep the state
   * of every input, so that the determinism check has a broken harness to
   * reject. */
#else
  fuzz_snapshot_restore();
#endif
  return 0;
}
