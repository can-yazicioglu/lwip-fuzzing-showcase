/*
 * Structure-aware option: a libFuzzer custom mutator that repairs the IGMP
 * checksum after seven mutations in eight. It is linked only into
 * fuzz_lwip_igmp.
 *
 * Why IGMP. The harness turns off checksum verification for IPv4, UDP, TCP,
 * ICMP and ICMPv6 (src/config/lwipopts.h), as lwIP's own fuzz harness does.
 * igmp_input() has no such option and always verifies the IGMP checksum, so
 * a mutation inside an IGMP message almost always makes lwIP drop it before
 * any code behind the check runs. libFuzzer cannot learn its way past that
 * test, because the checksum depends on every byte of the message.
 *
 * What it does. libFuzzer mutates the input exactly as usual
 * (LLVMFuzzerMutate). Then, in seven mutations out of eight, this code walks
 * the input the way the harness reads it (docs/harness.md) and rewrites the
 * checksum of every IGMP message it finds, over exactly the bytes
 * igmp_input() checks:
 *
 *   - records: delay:u32be len_flags:u16be frame, read while more than six
 *     bytes remain, at most 64 frames, a zero length skipped, the length
 *     capped at 1514 and at the bytes left (run_records() in fuzz_lwip.c),
 *   - an unfragmented IPv4 packet with protocol 2 behind a plain Ethernet
 *     header (VLAN support is off in this configuration),
 *   - the bytes that end up in the first pbuf of the chain the harness
 *     builds (make_rx_chain() in fuzz_lwip.c). igmp_input() computes the
 *     checksum over p->len, the first pbuf only, after ethernet_input() and
 *     ip4_input() have removed their headers and trimmed the packet to the
 *     IPv4 total length.
 *
 * The eighth mutation keeps whatever checksum it produced, so inputs with a
 * wrong checksum still occur and igmp_input()'s own rejection path stays
 * reachable. Always repairing would make that path, real code a device runs,
 * invisible to the fuzzer. libFuzzer's seed argument makes the choice, so
 * it follows libFuzzer's random sequence.
 *
 * Its limit. An application reply (docs/harness.md) sits between records
 * only when the stack delivers data to an application, which this walk
 * cannot know without running the stack. Up to the first reply the walk
 * sees the same frames as the harness. After one it may rewrite two bytes
 * that are not an IGMP checksum, which is simply one more mutation.
 *
 * The fuzz target is unchanged, so an input this variant finds means the
 * same thing to fuzz_lwip, repro_lwip and cov_lwip. This file is compiled
 * without coverage instrumentation, so libFuzzer's feedback comes from the
 * code under test alone.
 */
#include <stddef.h>
#include <stdint.h>

#include "mutator_igmp.h"

#if defined(__has_feature)
#if __has_feature(memory_sanitizer)
#define FUZZ_HAVE_MSAN 1
#endif
#endif

#if defined(FUZZ_HAVE_MSAN)
#include <sanitizer/msan_interface.h>
#endif

/* One mutation in KEEP_ONE_IN keeps its checksum as it is. */
#define KEEP_ONE_IN 8u

/* Provided by libFuzzer: one of its built-in mutations. */
size_t LLVMFuzzerMutate(uint8_t *data, size_t size, size_t max_size);
size_t LLVMFuzzerCustomMutator(uint8_t *data, size_t size, size_t max_size, unsigned int seed);

/* The record format and limits of src/harness/fuzz_lwip.c. */
#define RECORD_HEADER_LEN    6u
#define FRAME_LEN_MASK       0x07FFu
#define FRAME_MAX_LEN        1514u
#define CHUNK_SHIFT          11u
#define CHUNK_MASK           0x0Fu
#define MAX_FRAMES_PER_INPUT 64u

/* chunk_sizes[] of fuzz_lwip.c: the first pbuf of a frame delivered with
 * layout k holds chunk_sizes[k] bytes, or the whole frame when that is 0
 * or more than the frame length. */
static const uint16_t chunk_sizes[16] = {
  0, 1, 8, 14, 20, 34, 40, 42, 54, 60, 62, 64, 128, 256, 512, 1024
};

#define ETH_HLEN      14u
#define ETHTYPE_IPV4  0x0800u
#define IP_HLEN       20u
#define IP_PROTO_IGMP 2u
#define IP_OFFMASK_MF 0x3FFFu /* fragment offset plus the more-fragments flag */
#define IGMP_MINLEN   8u
#define IGMP_CHKSUM   2u      /* offset of the checksum in an IGMP message */

static uint16_t be16(const uint8_t *p)
{
  return (uint16_t)((p[0] << 8) | p[1]);
}

/* The Internet checksum (RFC 1071) of len bytes, as stored in a header. */
static uint16_t inet_checksum(const uint8_t *p, size_t len)
{
  uint32_t sum = 0;
  for (; len > 1u; p += 2, len -= 2u) {
    sum += be16(p);
  }
  if (len == 1u) {
    sum += (uint32_t)p[0] << 8;
  }
  while ((sum >> 16) != 0u) {
    sum = (sum & 0xFFFFu) + (sum >> 16);
  }
  return (uint16_t)~sum;
}

int igmp_repair_frame(uint8_t *frame, size_t len, unsigned layout)
{
  size_t first = chunk_sizes[layout & CHUNK_MASK];
  if (first == 0u || first > len) {
    first = len;
  }
  /* ethernet_input() drops a first pbuf of the Ethernet header or less. */
  if (first <= ETH_HLEN || be16(frame + 12) != ETHTYPE_IPV4) {
    return 0;
  }
  uint8_t *ip = frame + ETH_HLEN;
  size_t in_first = first - ETH_HLEN;
  size_t ihl = (size_t)(ip[0] & 0x0Fu) * 4u;
  /* ip4_input() needs the whole IPv4 header in the first pbuf and an IPv4
   * total length that fits the frame. The version and the protocol are read
   * only once the header is known to be there. */
  if (ihl < IP_HLEN || ihl > in_first) {
    return 0;
  }
  size_t total = be16(ip + 2);
  if ((ip[0] >> 4) != 4u || ip[9] != IP_PROTO_IGMP || total < ihl || total > len - ETH_HLEN ||
      (be16(ip + 6) & IP_OFFMASK_MF) != 0u) {
    return 0;
  }
  /* The packet is trimmed to its total length, then the IPv4 header goes. */
  size_t checked = (in_first < total ? in_first : total) - ihl;
  if (checked < IGMP_MINLEN) {
    return 0;
  }
  uint8_t *igmp = ip + ihl;
  igmp[IGMP_CHKSUM] = 0;
  igmp[IGMP_CHKSUM + 1] = 0;
  uint16_t sum = inet_checksum(igmp, checked);
  igmp[IGMP_CHKSUM] = (uint8_t)(sum >> 8);
  igmp[IGMP_CHKSUM + 1] = (uint8_t)(sum & 0xFFu);
  return 1;
}

size_t igmp_repair_input(uint8_t *data, size_t size)
{
  size_t pos = 0;
  size_t repaired = 0;
  unsigned frames = 0;
  while (size - pos > RECORD_HEADER_LEN && frames < MAX_FRAMES_PER_INPUT) {
    uint16_t len_flags = be16(data + pos + 4);
    size_t len = len_flags & FRAME_LEN_MASK;
    pos += RECORD_HEADER_LEN;
    if (len > FRAME_MAX_LEN) {
      len = FRAME_MAX_LEN;
    }
    if (len > size - pos) {
      len = size - pos;
    }
    if (len == 0u) {
      continue;
    }
    repaired += (size_t)igmp_repair_frame(data + pos, len, (len_flags >> CHUNK_SHIFT) & CHUNK_MASK);
    pos += len;
    frames++;
  }
  return repaired;
}

size_t LLVMFuzzerCustomMutator(uint8_t *data, size_t size, size_t max_size, unsigned int seed)
{
  size = LLVMFuzzerMutate(data, size, max_size);
#if defined(FUZZ_HAVE_MSAN)
  /* libFuzzer is not built with MemorySanitizer, so the bytes its mutations
   * copy in, such as a dictionary entry, keep the shadow of memory that only
   * uninstrumented code wrote. MemorySanitizer would then report this walk
   * for reading them although every byte is set. libFuzzer marks the input
   * as initialised before it calls this mutator and before it runs the
   * target, and this does the same for the bytes its mutation wrote. */
  __msan_unpoison(data, size);
#endif
  if (seed % KEEP_ONE_IN != 0u) {
    igmp_repair_input(data, size);
  }
  return size;
}
