/* Empty stand-in for the MCUXpresso SDK header that NXP's lwiperf.c
 * includes. The evaluation leaves NXP's lwiperf.c out of the build of
 * lwIP's own fuzz harness (it needs the SDK), but the include search still
 * reaches this header from other NXP files that only test for SDK macros. */
#ifndef EVAL_FSL_COMMON_STUB_H
#define EVAL_FSL_COMMON_STUB_H
#endif
