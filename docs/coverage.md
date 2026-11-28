# Coverage

Source-based line and function coverage of each lwIP tree, measured by
replaying a corpus through the coverage build (build/<tree>/cov_lwip) and
reading llvm-cov. Every total here is computed twice, from the llvm-cov
JSON export and from the TOTAL row of llvm-cov report, and the two agree.
The browsable HTML report for each tree is built next to this file under
out/coverage/<tree>/html (git-ignored).

Two numbers are reported, as docs/FAQ.md explains. The table counts only
what the corpus inputs execute, with the one-time boot excluded, which is
the honest measure of the corpus. Each tree's preamble also gives the
figure with the boot included.

Regenerate with scripts/coverage.sh. The same corpus and build give the
same file, so a rerun leaves it unchanged.

The minimised corpora these tables were measured from are not in this
public copy while the project's findings are under coordinated disclosure,
and they will be published with them. Until then a rerun here measures the
seed corpus, and the trial figures in the README can be rebuilt from the
seeds with scripts/trials.sh.

### upstream

Source coverage of the lwIP tree from 1082 corpus input(s). The per-file table and its TOTAL count only what the inputs execute, with the boot excluded. For reference, counting the boot as well brings the tree to 62.1% of lines and 69.2% of functions. Files the harness does not compile are not listed.

| File | Lines | Line coverage | Functions | Function coverage |
| ---- | ----: | ----: | ----: | ----: |
| src/apps/mdns/mdns.c | 1710 | 43.8% | 47 | 57.4% |
| src/apps/mdns/mdns_domain.c | 352 | 86.9% | 18 | 94.4% |
| src/apps/mdns/mdns_out.c | 689 | 61.1% | 32 | 81.2% |
| src/core/def.c | 112 | 38.4% | 8 | 50.0% |
| src/core/dns.c | 659 | 57.5% | 20 | 60.0% |
| src/core/inet_chksum.c | 188 | 48.4% | 11 | 54.5% |
| src/core/init.c | 36 | 0.0% | 1 | 0.0% |
| src/core/ip.c | 49 | 0.0% | 4 | 0.0% |
| src/core/ipv4/acd.c | 246 | 19.9% | 11 | 27.3% |
| src/core/ipv4/autoip.c | 147 | 4.1% | 12 | 8.3% |
| src/core/ipv4/dhcp.c | 999 | 38.3% | 37 | 45.9% |
| src/core/ipv4/etharp.c | 543 | 73.5% | 19 | 63.2% |
| src/core/ipv4/icmp.c | 208 | 71.6% | 4 | 75.0% |
| src/core/ipv4/igmp.c | 374 | 22.7% | 18 | 27.8% |
| src/core/ipv4/ip4.c | 396 | 82.3% | 9 | 77.8% |
| src/core/ipv4/ip4_addr.c | 167 | 10.2% | 6 | 16.7% |
| src/core/ipv4/ip4_frag.c | 470 | 55.7% | 11 | 54.5% |
| src/core/ipv6/dhcp6.c | 391 | 66.2% | 23 | 65.2% |
| src/core/ipv6/ethip6.c | 25 | 100.0% | 1 | 100.0% |
| src/core/ipv6/icmp6.c | 146 | 70.5% | 9 | 55.6% |
| src/core/ipv6/ip6.c | 677 | 78.9% | 8 | 87.5% |
| src/core/ipv6/ip6_addr.c | 220 | 0.0% | 3 | 0.0% |
| src/core/ipv6/ip6_frag.c | 456 | 39.9% | 8 | 25.0% |
| src/core/ipv6/mld6.c | 281 | 50.5% | 13 | 53.8% |
| src/core/ipv6/nd6.c | 1361 | 70.7% | 31 | 77.4% |
| src/core/mem.c | 23 | 73.9% | 5 | 60.0% |
| src/core/memp.c | 68 | 70.6% | 8 | 75.0% |
| src/core/netif.c | 763 | 12.7% | 35 | 17.1% |
| src/core/pbuf.c | 622 | 61.6% | 38 | 68.4% |
| src/core/tcp.c | 1198 | 40.2% | 54 | 42.6% |
| src/core/tcp_in.c | 1194 | 71.2% | 13 | 84.6% |
| src/core/tcp_out.c | 1039 | 78.9% | 31 | 93.5% |
| src/core/timeouts.c | 147 | 68.0% | 10 | 70.0% |
| src/core/udp.c | 545 | 50.3% | 17 | 41.2% |
| src/include/lwip/acd.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns_opts.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns_out.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/arch.h | 0 | n/a | 0 | n/a |
| src/include/lwip/autoip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/debug.h | 0 | n/a | 0 | n/a |
| src/include/lwip/def.h | 0 | n/a | 0 | n/a |
| src/include/lwip/dhcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/dhcp6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/dns.h | 0 | n/a | 0 | n/a |
| src/include/lwip/icmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/igmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/inet_chksum.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip4.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip4_addr.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip6_addr.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip6_zone.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip_addr.h | 0 | n/a | 0 | n/a |
| src/include/lwip/memp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/mld6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/nd6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/netif.h | 0 | n/a | 0 | n/a |
| src/include/lwip/opt.h | 0 | n/a | 0 | n/a |
| src/include/lwip/pbuf.h | 0 | n/a | 0 | n/a |
| src/include/lwip/priv/memp_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/priv/nd6_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/priv/tcp_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/acd.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/autoip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/dhcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/dhcp6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/dns.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/etharp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ethernet.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/icmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/igmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ip4.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ip6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/mld6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/nd6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/tcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/udp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/sys.h | 0 | n/a | 0 | n/a |
| src/include/lwip/tcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/tcpbase.h | 0 | n/a | 0 | n/a |
| src/include/lwip/timeouts.h | 0 | n/a | 0 | n/a |
| src/include/lwip/udp.h | 0 | n/a | 0 | n/a |
| src/netif/ethernet.c | 124 | 77.4% | 2 | 100.0% |
| **TOTAL** | **16625** | **54.4%** | **577** | **56.8%** |

### master

Source coverage of the lwIP tree from 1376 corpus input(s). The per-file table and its TOTAL count only what the inputs execute, with the boot excluded. For reference, counting the boot as well brings the tree to 62.1% of lines and 69.3% of functions. Files the harness does not compile are not listed.

| File | Lines | Line coverage | Functions | Function coverage |
| ---- | ----: | ----: | ----: | ----: |
| src/apps/mdns/mdns.c | 1728 | 29.6% | 47 | 48.9% |
| src/apps/mdns/mdns_domain.c | 352 | 76.4% | 18 | 83.3% |
| src/apps/mdns/mdns_out.c | 689 | 61.1% | 32 | 81.2% |
| src/core/def.c | 112 | 29.5% | 8 | 50.0% |
| src/core/dns.c | 659 | 58.1% | 20 | 60.0% |
| src/core/inet_chksum.c | 188 | 48.4% | 11 | 54.5% |
| src/core/init.c | 36 | 0.0% | 1 | 0.0% |
| src/core/ip.c | 49 | 0.0% | 4 | 0.0% |
| src/core/ipv4/acd.c | 246 | 22.4% | 11 | 27.3% |
| src/core/ipv4/autoip.c | 148 | 4.1% | 12 | 8.3% |
| src/core/ipv4/dhcp.c | 1013 | 49.7% | 37 | 45.9% |
| src/core/ipv4/etharp.c | 552 | 73.9% | 19 | 63.2% |
| src/core/ipv4/icmp.c | 208 | 74.0% | 4 | 100.0% |
| src/core/ipv4/igmp.c | 374 | 22.7% | 18 | 27.8% |
| src/core/ipv4/ip4.c | 409 | 82.4% | 9 | 77.8% |
| src/core/ipv4/ip4_addr.c | 167 | 10.2% | 6 | 16.7% |
| src/core/ipv4/ip4_frag.c | 472 | 64.4% | 11 | 63.6% |
| src/core/ipv6/dhcp6.c | 391 | 69.6% | 23 | 65.2% |
| src/core/ipv6/ethip6.c | 25 | 100.0% | 1 | 100.0% |
| src/core/ipv6/icmp6.c | 146 | 71.9% | 9 | 55.6% |
| src/core/ipv6/ip6.c | 692 | 79.6% | 9 | 88.9% |
| src/core/ipv6/ip6_addr.c | 220 | 0.0% | 3 | 0.0% |
| src/core/ipv6/ip6_frag.c | 458 | 44.3% | 8 | 25.0% |
| src/core/ipv6/mld6.c | 281 | 55.9% | 13 | 61.5% |
| src/core/ipv6/nd6.c | 1363 | 72.0% | 33 | 78.8% |
| src/core/mem.c | 23 | 73.9% | 5 | 60.0% |
| src/core/memp.c | 68 | 70.6% | 8 | 75.0% |
| src/core/netif.c | 768 | 13.9% | 35 | 20.0% |
| src/core/pbuf.c | 622 | 61.6% | 38 | 68.4% |
| src/core/tcp.c | 1198 | 41.7% | 54 | 48.1% |
| src/core/tcp_in.c | 1226 | 71.1% | 13 | 84.6% |
| src/core/tcp_out.c | 1039 | 78.6% | 31 | 90.3% |
| src/core/timeouts.c | 149 | 67.1% | 10 | 70.0% |
| src/core/udp.c | 545 | 50.6% | 17 | 47.1% |
| src/include/lwip/acd.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns_opts.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns_out.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/arch.h | 0 | n/a | 0 | n/a |
| src/include/lwip/autoip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/debug.h | 0 | n/a | 0 | n/a |
| src/include/lwip/def.h | 0 | n/a | 0 | n/a |
| src/include/lwip/dhcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/dhcp6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/dns.h | 0 | n/a | 0 | n/a |
| src/include/lwip/icmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/igmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/inet_chksum.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip4.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip4_addr.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip6_addr.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip6_zone.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip_addr.h | 0 | n/a | 0 | n/a |
| src/include/lwip/memp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/mld6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/nd6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/netif.h | 0 | n/a | 0 | n/a |
| src/include/lwip/opt.h | 0 | n/a | 0 | n/a |
| src/include/lwip/pbuf.h | 0 | n/a | 0 | n/a |
| src/include/lwip/priv/memp_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/priv/nd6_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/priv/tcp_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/acd.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/autoip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/dhcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/dhcp6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/dns.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/etharp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ethernet.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/icmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/igmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ip4.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ip6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/mld6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/nd6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/tcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/udp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/sys.h | 0 | n/a | 0 | n/a |
| src/include/lwip/tcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/tcpbase.h | 0 | n/a | 0 | n/a |
| src/include/lwip/timeouts.h | 0 | n/a | 0 | n/a |
| src/include/lwip/udp.h | 0 | n/a | 0 | n/a |
| src/netif/ethernet.c | 124 | 77.4% | 2 | 100.0% |
| **TOTAL** | **16740** | **54.3%** | **580** | **57.2%** |

### nxp

Source coverage of the lwIP tree from 1204 corpus input(s). The per-file table and its TOTAL count only what the inputs execute, with the boot excluded. For reference, counting the boot as well brings the tree to 62.3% of lines and 69.4% of functions. Files the harness does not compile are not listed.

| File | Lines | Line coverage | Functions | Function coverage |
| ---- | ----: | ----: | ----: | ----: |
| src/apps/mdns/mdns.c | 1752 | 36.7% | 48 | 52.1% |
| src/apps/mdns/mdns_domain.c | 347 | 76.7% | 18 | 83.3% |
| src/apps/mdns/mdns_out.c | 719 | 58.6% | 35 | 74.3% |
| src/core/def.c | 112 | 29.5% | 8 | 50.0% |
| src/core/dns.c | 659 | 59.2% | 20 | 60.0% |
| src/core/inet_chksum.c | 188 | 48.4% | 11 | 54.5% |
| src/core/init.c | 35 | 0.0% | 1 | 0.0% |
| src/core/ip.c | 49 | 0.0% | 4 | 0.0% |
| src/core/ipv4/acd.c | 246 | 19.9% | 11 | 27.3% |
| src/core/ipv4/autoip.c | 148 | 4.1% | 12 | 8.3% |
| src/core/ipv4/dhcp.c | 1016 | 49.8% | 37 | 45.9% |
| src/core/ipv4/etharp.c | 543 | 73.5% | 19 | 63.2% |
| src/core/ipv4/icmp.c | 203 | 65.5% | 4 | 75.0% |
| src/core/ipv4/igmp.c | 367 | 21.8% | 18 | 27.8% |
| src/core/ipv4/ip4.c | 403 | 81.1% | 9 | 77.8% |
| src/core/ipv4/ip4_addr.c | 167 | 10.2% | 6 | 16.7% |
| src/core/ipv4/ip4_frag.c | 472 | 57.0% | 11 | 54.5% |
| src/core/ipv6/dhcp6.c | 1013 | 52.0% | 51 | 66.7% |
| src/core/ipv6/ethip6.c | 25 | 100.0% | 1 | 100.0% |
| src/core/ipv6/icmp6.c | 145 | 69.7% | 9 | 55.6% |
| src/core/ipv6/ip6.c | 677 | 79.3% | 8 | 87.5% |
| src/core/ipv6/ip6_addr.c | 259 | 5.0% | 5 | 20.0% |
| src/core/ipv6/ip6_frag.c | 458 | 47.6% | 8 | 25.0% |
| src/core/ipv6/mld6.c | 478 | 53.1% | 18 | 61.1% |
| src/core/ipv6/nd6.c | 1476 | 74.9% | 35 | 85.7% |
| src/core/mem.c | 23 | 73.9% | 5 | 60.0% |
| src/core/memp.c | 68 | 70.6% | 8 | 75.0% |
| src/core/netif.c | 766 | 14.0% | 35 | 20.0% |
| src/core/pbuf.c | 622 | 62.7% | 38 | 68.4% |
| src/core/tcp.c | 1198 | 41.7% | 54 | 48.1% |
| src/core/tcp_in.c | 1197 | 76.9% | 13 | 92.3% |
| src/core/tcp_out.c | 1039 | 78.9% | 31 | 93.5% |
| src/core/timeouts.c | 155 | 65.8% | 11 | 63.6% |
| src/core/udp.c | 545 | 51.0% | 17 | 47.1% |
| src/include/lwip/acd.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns_opts.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns_out.h | 0 | n/a | 0 | n/a |
| src/include/lwip/apps/mdns_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/arch.h | 0 | n/a | 0 | n/a |
| src/include/lwip/autoip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/debug.h | 0 | n/a | 0 | n/a |
| src/include/lwip/def.h | 0 | n/a | 0 | n/a |
| src/include/lwip/dhcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/dhcp6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/dns.h | 0 | n/a | 0 | n/a |
| src/include/lwip/icmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/igmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/inet_chksum.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip4.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip4_addr.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip6_addr.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip6_zone.h | 0 | n/a | 0 | n/a |
| src/include/lwip/ip_addr.h | 0 | n/a | 0 | n/a |
| src/include/lwip/memp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/mld6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/nd6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/netif.h | 0 | n/a | 0 | n/a |
| src/include/lwip/opt.h | 0 | n/a | 0 | n/a |
| src/include/lwip/pbuf.h | 0 | n/a | 0 | n/a |
| src/include/lwip/priv/memp_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/priv/nd6_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/priv/tcp_priv.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/acd.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/autoip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/dhcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/dhcp6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/dns.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/etharp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ethernet.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/icmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/igmp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ip.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ip4.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/ip6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/mld6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/nd6.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/tcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/prot/udp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/sys.h | 0 | n/a | 0 | n/a |
| src/include/lwip/tcp.h | 0 | n/a | 0 | n/a |
| src/include/lwip/tcpbase.h | 0 | n/a | 0 | n/a |
| src/include/lwip/timeouts.h | 0 | n/a | 0 | n/a |
| src/include/lwip/udp.h | 0 | n/a | 0 | n/a |
| src/netif/ethernet.c | 124 | 77.4% | 2 | 100.0% |
| **TOTAL** | **17694** | **54.8%** | **621** | **58.0%** |

