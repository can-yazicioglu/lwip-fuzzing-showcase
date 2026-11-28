# Differential coverage of the NXP fork

The NXP fork of lwIP (`mcux_main` at `d9c988d7`) branches from upstream lwIP at `3d896ba0`. Its own changes are `git diff 3d896ba0 d9c988d7 -- src`: 75 files changed or added (25 of them new), 0 removed, and 12,871 lines added or changed.

This report measures which of those lines the harness reaches. The measure is the one in docs/coverage.md: inputs-only line coverage of each tree's coverage build, one profile per input with the boot excluded. Inputs: nxp 2,372 files, master 2,804 files, upstream 2,392 files.

Every number was read two ways, the lines from llvm-cov's LCOV export and again from llvm-cov show, the functions from the LCOV export and again from the JSON export, and the two agree. Both ways count the lines of a macro definition that ran through its expansions, so a file can have a few more lines here than in docs/coverage.md, whose per-file tables come from llvm-cov's function summaries.

Corpora: for each tree, the seed corpus and the corpora of its five phase5 trials, merged with libFuzzer -merge=1.

## Summary

- The harness compiles 38 of the 75 files NXP changed or added. In them NXP added or changed 1,596 executable lines, and the corpus reaches 971 of them (60.8%).
- NXP added or changed 98 functions in compiled code, and the corpus reaches 63 of them.
- Each trial on its own, the seed corpus plus what that trial added, reaches a median of 871 of those lines (lowest 848, highest 907) and 60 of the functions (lowest 60, highest 62), over 5 trials of `phase5`.
- 19 changed source files are not compiled into the harness, mostly applications (apps/altcp_tls, apps/httpsrv, apps/lwiperf). A packet-input fuzzer does not exercise them, so they are out of scope and listed at the end.
- 18 changed headers hold no executable lines in the build (declarations and macros), so line coverage does not apply to them.

## By area

| Area | Files | NXP lines, executable | Reached | Reached % |
|------|:-----:|:---------------------:|:-------:|:---------:|
| core/ipv6 | 7 | 1,491 | 952 | 63.8% |
| apps/mdns | 3 | 69 | 0 | 0.0% |
| core/ipv4 | 5 | 16 | 9 | 56.2% |
| include | 16 | 11 | 9 | 81.8% |
| core | 6 | 8 | 0 | 0.0% |
| netif | 1 | 1 | 1 | 100.0% |

## By file

The first three columns count NXP's lines and what the merged corpus reaches. The whole-file columns give each tree's line coverage of the same path in its 5 trials of `phase5`, measured one trial at a time: the median, then the lowest and the highest trial in brackets. A dash means the file does not exist in that tree.

| File | NXP lines, executable | Reached | Reached % | Whole file, nxp | Whole file, master | Whole file, upstream |
|------|:---:|:---:|:---:|:---:|:---:|:---:|
| `src/apps/mdns/mdns.c` | 39 | 0 | 0.0% | 43.7% (35.9% to 45.1%) of 1,770 | 37.7% (33.8% to 45.1%) of 1,746 | 45.9% (44.6% to 51.9%) of 1,728 |
| `src/apps/mdns/mdns_out.c` | 30 | 0 | 0.0% | 58.6% (58.6% to 60.1%) of 719 | 61.1% (61.1% to 62.7%) of 689 | 62.7% (61.1% to 62.7%) of 689 |
| `src/core/netif.c` | 2 | 0 | 0.0% | 14.2% (12.9% to 19.5%) of 769 | 14.1% (14.1% to 14.1%) of 771 | 12.9% (12.9% to 19.6%) of 766 |
| `src/core/timeouts.c` | 6 | 0 | 0.0% | 66.2% (66.2% to 66.2%) of 157 | 70.9% (67.5% to 70.9%) of 151 | 70.5% (68.5% to 70.5%) of 149 |
| `src/core/ipv4/dhcp.c` | 16 | 9 | 56.2% | 50.5% (49.7% to 51.8%) of 1,045 | 49.5% (38.0% to 49.5%) of 1,042 | 50.3% (49.8% to 50.5%) of 1,028 |
| `src/core/ipv6/dhcp6.c` | 843 | 435 | 51.6% | 51.8% (49.3% to 52.7%) of 1,014 | 71.4% (70.4% to 71.9%) of 399 | 70.4% (70.4% to 71.4%) of 399 |
| `src/core/ipv6/icmp6.c` | 2 | 0 | 0.0% | 69.7% (69.7% to 71.0%) of 145 | 82.2% (70.5% to 82.2%) of 146 | 70.5% (70.5% to 71.9%) of 146 |
| `src/core/ipv6/ip6_addr.c` | 39 | 19 | 48.7% | 7.3% (5.0% to 7.3%) of 260 | 0.0% (0.0% to 0.0%) of 221 | 0.0% (0.0% to 0.0%) of 221 |
| `src/core/ipv6/mld6.c` | 359 | 273 | 76.0% | 52.5% (44.6% to 64.7%) of 482 | 57.9% (57.2% to 59.3%) of 285 | 57.2% (51.9% to 61.8%) of 285 |
| `src/core/ipv6/nd6.c` | 248 | 225 | 90.7% | 75.4% (74.6% to 80.1%) of 1,479 | 73.5% (72.0% to 77.2%) of 1,366 | 73.1% (71.9% to 75.6%) of 1,364 |
| `src/include/lwip/ip6_addr.h` | 5 | 5 | 100.0% | 94.7% (94.7% to 95.6%) of 114 | 94.7% (94.7% to 95.6%) of 114 | 94.7% (94.7% to 95.6%) of 114 |
| `src/include/lwip/mld6.h` | 1 | 1 | 100.0% | 100.0% (100.0% to 100.0%) of 2 | 100.0% (100.0% to 100.0%) of 2 | 100.0% (100.0% to 100.0%) of 2 |
| `src/include/lwip/opt.h` | 1 | 1 | 100.0% | 89.7% (89.7% to 89.7%) of 39 | 92.1% (92.1% to 92.1%) of 38 | 92.1% (92.1% to 92.1%) of 38 |
| `src/include/lwip/prot/dhcp6.h` | 4 | 2 | 50.0% | 61.9% (61.9% to 66.7%) of 21 | 88.9% (88.9% to 88.9%) of 9 | 88.9% (88.9% to 88.9%) of 9 |
| `src/netif/ethernet.c` | 1 | 1 | 100.0% | 77.4% (77.4% to 77.4%) of 124 | 77.4% (77.4% to 77.4%) of 124 | 77.4% (77.4% to 77.4%) of 124 |

## Functions NXP added or changed

Reached by the corpus (63 of 98):

- `src/core/ipv4/dhcp.c`: `dhcp_discover`, `dhcp_fine_tmr`, `dhcp_select`
- `src/core/ipv6/dhcp6.c`: `dhcp6_1s_tick`, `dhcp6_create_msg`, `dhcp6_find_option`, `dhcp6_msg_finalize`, `dhcp6_nd6_ra_trigger`, `dhcp6_option_client_identifier`, `dhcp6_option_client_identifier_size`, `dhcp6_option_elapsed`, `dhcp6_option_elapsed_size`, `dhcp6_option_ia_na`, `dhcp6_option_ia_na_size`, `dhcp6_option_ia_pd`, `dhcp6_option_ia_pd_size`, `dhcp6_option_optionrequest`, `dhcp6_option_optionrequest_size`, `dhcp6_option_server_identifier`, `dhcp6_option_server_identifier_size`, `dhcp6_option_unsigned`, `dhcp6_parse_and_store_serverid`, `dhcp6_parse_ia_na`, `dhcp6_parse_ia_pd`, `dhcp6_recv`, `dhcp6_request`, `dhcp6_send_stateful_msg`, `dhcp6_set_state`, `dhcp6_solicitation`, `dhcp6_timeout`, `dhcp6_tmr`, `dhcp6_update_retrans_timeout`, `is_addr_advertised`, `is_prefix_advertised`, `set_addr_not_advertised`, `set_prefix_not_delegated`
- `src/core/ipv6/icmp6.c`: `icmp6_input`
- `src/core/ipv6/ip6_addr.c`: `ip6_addr_prefix_eq`
- `src/core/ipv6/mld6.c`: `mld6_get_data`, `mld6_group_to_packet`, `mld6_input`, `mld6_joingroup_netif`, `mld6_leavegroup_netif`, `mld6_lookfor_group`, `mld6_report_change`, `mld6_report_groups`, `mld6_send`, `mld6_set_change_report_tmr`, `mld6_set_general_report_tmr`, `mld6_set_max_response_delay`, `mld6_tmr`
- `src/core/ipv6/nd6.c`: `nd6_better_route`, `nd6_find_route`, `nd6_free_route`, `nd6_get_next_hop_entry`, `nd6_get_onlink_prefix`, `nd6_get_route`, `nd6_input`, `nd6_new_onlink_prefix`, `nd6_new_route`, `nd6_select_route`, `nd6_tmr`
- `src/netif/ethernet.c`: `ethernet_output`

Not reached by any input (35). Some of them, such as netif_add, run only during the boot, which this measure leaves out, so they are not reachable from a packet:

- `src/apps/mdns/mdns.c`: `mdns_resp_remove_netif`, `mdns_stop_tc_question_timeouts`
- `src/apps/mdns/mdns_out.c`: `mdns_stop_multicast_timeouts_ipv4`, `mdns_stop_multicast_timeouts_ipv6`, `mdns_stop_timeout`
- `src/core/ipv4/dhcp.c`: `dhcp_bind`, `dhcp_conflict_callback`, `dhcp_rebind`, `dhcp_reboot`, `dhcp_release_and_stop`, `dhcp_renew`, `dhcp_start`
- `src/core/ipv6/dhcp6.c`: `dhcp6_disable`, `dhcp6_enable`, `dhcp6_free_struct`, `dhcp6_get_delegated_prefix`, `dhcp6_get_struct`, `dhcp6_information_request`, `dhcp6_option_byte`, `dhcp6_parse_and_check_serverid_different`, `dhcp6_parse_dns_servers`, `dhcp6_rebind`, `dhcp6_register_pd_callback`, `dhcp6_release`, `dhcp6_renew`, `dhcp6_set_client_id_duid`, `dhcp6_set_struct`
- `src/core/ipv6/ip6_addr.c`: `ip6_addr_net_by_mask`
- `src/core/ipv6/mld6.c`: `mld6_get_or_alloc_data`, `mld6_new_group`, `mld6_stop`
- `src/core/ipv6/nd6.c`: `nd6_cleanup_netif`
- `src/core/netif.c`: `netif_add`, `netif_create_ip6_linklocal_address`
- `src/core/timeouts.c`: `sys_timeouts_deinit`

## Not compiled into the harness

- `src/api/sockets.c`
- `src/apps/altcp_tls/altcp_tls_mbedtls.c`
- `src/apps/altcp_tls/altcp_tls_mbedtls_mem.c`
- `src/apps/httpsrv/httpsrv.c`
- `src/apps/httpsrv/httpsrv_base64.c`
- `src/apps/httpsrv/httpsrv_fs.c`
- `src/apps/httpsrv/httpsrv_script.c`
- `src/apps/httpsrv/httpsrv_sha1.c`
- `src/apps/httpsrv/httpsrv_supp.c`
- `src/apps/httpsrv/httpsrv_task.c`
- `src/apps/httpsrv/httpsrv_tls.c`
- `src/apps/httpsrv/httpsrv_utf8.c`
- `src/apps/httpsrv/httpsrv_ws.c`
- `src/apps/httpsrv/httpsrv_ws_api.c`
- `src/apps/httpsrv/mkfs/mkfs.pl`
- `src/apps/lwiperf/lwiperf.c`
- `src/netif/lowpan6.c`
- `src/netif/lowpan6_common.c`
- `src/netif/slipif.c`

## Changed headers without executable lines

- `src/apps/altcp_tls/altcp_tls_mbedtls_structs.h`
- `src/apps/httpsrv/httpsrv.h`
- `src/apps/httpsrv/httpsrv_base64.h`
- `src/apps/httpsrv/httpsrv_config.h`
- `src/apps/httpsrv/httpsrv_fs.h`
- `src/apps/httpsrv/httpsrv_port.h`
- `src/apps/httpsrv/httpsrv_prv.h`
- `src/apps/httpsrv/httpsrv_script.h`
- `src/apps/httpsrv/httpsrv_sha1.h`
- `src/apps/httpsrv/httpsrv_supp.h`
- `src/apps/httpsrv/httpsrv_tls.h`
- `src/apps/httpsrv/httpsrv_utf8.h`
- `src/apps/httpsrv/httpsrv_ws.h`
- `src/apps/httpsrv/httpsrv_ws_prv.h`
- `src/include/lwip/apps/httpd_opts.h`
- `src/include/lwip/apps/lwiperf.h`
- `src/include/lwip/prot/icmp6.h`
- `src/include/lwip/sockets.h`
