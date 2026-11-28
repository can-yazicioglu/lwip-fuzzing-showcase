/*
 * Force-included (clang -include) into every lwIP source file and into
 * src/harness/fuzz_state.c, and into nothing else.
 *
 * The pragma tells clang to place all writable global and static variables
 * of the translation unit into the sections lwip_data (initialised) and
 * lwip_bss (zero-initialised) instead of .data and .bss. The linker then
 * provides __start_lwip_data, __stop_lwip_data, __start_lwip_bss and
 * __stop_lwip_bss, which is how src/harness/snapshot.c finds the complete
 * lwIP state without listing a single variable by hand.
 */
#pragma clang section bss = "lwip_bss" data = "lwip_data"
