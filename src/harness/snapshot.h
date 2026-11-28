/*
 * Snapshot and restore of the complete lwIP state between fuzz inputs.
 *
 * lwIP keeps its state in global and static variables (pcb lists, the
 * timeout list, ARP and neighbour caches, reassembly queues, DNS and mDNS
 * tables, counters such as the TCP initial sequence number) and in heap
 * blocks reached from them. libFuzzer runs every input in the same process,
 * so without a reset each input would start from whatever the previous
 * inputs left behind. That makes coverage noisy and crashes hard to
 * reproduce.
 *
 * This module makes every input start from exactly the same state:
 *
 * 1. Globals. Every lwIP source file (and src/harness/fuzz_state.c) is
 *    compiled with src/config/fuzz_sections.h force-included, which places
 *    all of its writable global data in two linker sections, lwip_data and
 *    lwip_bss. fuzz_snapshot_take() copies both sections, and
 *    fuzz_snapshot_restore() copies them back.
 *
 * 2. Heap. lwIP allocates through fuzz_mem_malloc() and friends (see
 *    lwipopts.h). Blocks allocated before the snapshot ("init blocks") are
 *    never really freed: when lwIP frees one, the block is poisoned so that
 *    any later access is reported by AddressSanitizer, and restore brings
 *    back its contents. Blocks allocated after the snapshot ("iteration
 *    blocks") are real malloc() blocks. When lwIP frees one it is freed for
 *    real (AddressSanitizer then catches use after free). Restore frees all
 *    iteration blocks that are still alive, because nothing in the restored
 *    state can point to them.
 */
#ifndef FUZZ_SNAPSHOT_H
#define FUZZ_SNAPSHOT_H

#include <stddef.h>

/* Record the current lwIP state. Call once, after the stack is set up. */
void fuzz_snapshot_take(void);

/* Return lwIP to the recorded state. Call after every input. */
void fuzz_snapshot_restore(void);

/* Number of iteration blocks that are currently alive. */
size_t fuzz_snapshot_live_iter_blocks(void);

#endif /* FUZZ_SNAPSHOT_H */
