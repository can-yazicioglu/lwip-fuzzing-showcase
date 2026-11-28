/*
 * The IGMP checksum repair of the custom mutator in mutator_igmp.c, exposed
 * so tests/harness/igmp_repair_tool.c can check it without libFuzzer.
 */
#ifndef LWIP_FUZZ_MUTATOR_IGMP_H
#define LWIP_FUZZ_MUTATOR_IGMP_H

#include <stddef.h>
#include <stdint.h>

/* Rewrites the IGMP checksum of one frame, delivered with pbuf chain layout
 * `layout`, over exactly the bytes lwIP's igmp_input() checks. Returns 1 if
 * the frame holds an IGMP message lwIP would check, 0 if it was left alone. */
int igmp_repair_frame(uint8_t *frame, size_t len, unsigned layout);

/* Walks an input's records the way the harness reads them and repairs every
 * IGMP message. Returns the number of messages repaired. */
size_t igmp_repair_input(uint8_t *data, size_t size);

#endif
