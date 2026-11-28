#!/usr/bin/env python3
"""Generate the seed corpus in corpus/seed/.

Each seed is a short conversation with the harness that a real peer could
have, written in the harness input format (tools/fuzzinput.py). Values that
lwIP picks at run time, such as TCP initial sequence numbers, local ports
and DNS transaction ids, are learned by probing. The generator runs the
partial seed through the harness (build/<flavor>/repro_lwip with a packet
trace), reads what lwIP sent back, and writes the next frame the way the
peer would. The harness is deterministic, so a learned value stays valid
when the seed is replayed.

A seed is generated once per lwIP tree. If all trees give the same bytes
the seed is written as <name>.bin, otherwise one file per distinct result
is written, named after the trees it was made for. Every file is described
in the manifest (corpus/seed-manifest.json by default): the offset, layout
and scapy summary of each record, and where each application reply sits.
tools/check_seeds.py checks the corpus against it.

Usage: tools/gen_seeds.py [--out DIR] [--manifest FILE] [--flavor NAME]...
Needs the repro_lwip binaries from scripts/build.sh. Must not run as root.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from scapy.contrib.igmp import IGMP
from scapy.layers.dhcp import BOOTP, DHCP
from scapy.layers.dhcp6 import (
    DUID_LL,
    DHCP6_Advertise,
    DHCP6_Reply,
    DHCP6OptClientId,
    DHCP6OptDNSServers,
    DHCP6OptIA_NA,
    DHCP6OptIAAddress,
    DHCP6OptServerId,
)
from scapy.layers.dns import DNS, DNSQR, DNSRR
from scapy.layers.inet import ICMP, IP, TCP, UDP, fragment
from scapy.layers.inet6 import (
    ICMPv6EchoReply,
    ICMPv6EchoRequest,
    ICMPv6MLQuery,
    ICMPv6ND_NA,
    ICMPv6ND_NS,
    ICMPv6ND_RA,
    ICMPv6NDOptDstLLAddr,
    ICMPv6NDOptMTU,
    ICMPv6NDOptPrefixInfo,
    ICMPv6NDOptSrcLLAddr,
    IPv6,
    IPv6ExtHdrFragment,
    IPv6ExtHdrHopByHop,
    RouterAlert,
    fragment6,
)
from scapy.layers.l2 import ARP, Ether
from scapy.packet import NoPayload, Packet, Raw

from fuzzinput import NETIF_DHCP, NETIF_ETH, app_reply, record
from harnessrun import FLAVORS, ROOT, Harness, TraceFrame

# ------------------------------------------------------------------ addresses
# The harness side (src/harness/fuzz_lwip.c).
MAC_FZ = "00:23:c1:de:d0:0d"
IP_FZ = "172.30.115.84"
LL_FZ = "fe80::223:c1ff:fede:d00d"
# The second interface "dh", the DHCPv4 client. It has no IPv4 address at boot.
MAC_DH = "00:23:c1:de:d0:0e"
# The peer that the harness clients talk to. It has a static ARP entry.
MAC_PEER = "28:00:00:22:2b:38"
IP_PEER = "172.30.115.37"
LL_PEER = "fe80::2a00:ff:fe22:2b38"
# The gateway, which is also DNS server 0. It has no static ARP entry.
MAC_GW = "28:00:00:00:00:01"
IP_GW = "172.30.115.1"
# Another host on the link, known to nobody.
MAC_OTHER = "28:00:00:00:00:50"
IP_OTHER = "172.30.115.50"
MAC_BROADCAST = "ff:ff:ff:ff:ff:ff"

PORT_TCP_SERVER = 80
PORT_UDP_SERVER = 161
DNS_NAME_A = "fuzz.lwip.example."
DNS_NAME_AAAA = "fuzz6.lwip.example."
# Answers use documentation addresses (RFC 5737 and RFC 3849).
DNS_ANSWER_A = "192.0.2.80"
DNS_ANSWER_AAAA = "2001:db8::80"

# TCP options of a typical modern peer, so that lwIP negotiates MSS, window
# scaling, SACK and timestamps (all enabled in src/config/lwipopts.h).
def peer_tcp_options(ts_val: int, ts_ecr: int) -> list:
    return [("MSS", 1460), ("SAckOK", b""), ("Timestamp", (ts_val, ts_ecr)),
            ("NOP", None), ("WScale", 7)]


def tcp_timestamp(pkt: Packet) -> tuple[int, int] | None:
    for name, value in pkt[TCP].options:
        if name == "Timestamp":
            return value
    return None


class SeedError(Exception):
    """lwIP did not answer the way the seed expects."""


# ------------------------------------------------------------------ conversation


@dataclass
class Conversation:
    """Builds one seed for one lwIP tree, record by record."""

    harness: Harness
    data: bytearray = field(default_factory=bytearray)
    frames: list[bytes] = field(default_factory=list)
    records: list[dict] = field(default_factory=list)
    # The harness reads an application reply only while more than 2 bytes
    # are left, like the lwIP harness. A zero-length reply (close the TCP
    # connection) at the very end therefore needs one byte after it. One
    # byte can never form a record, so it changes nothing else.
    pad_end: bool = False

    @property
    def boot_sent(self) -> list[Packet]:
        """Frames lwIP sent during the boot, dissected."""
        return [Ether(frame) for _time, frame in self.harness.boot]

    def send(self, pkt: Packet, *, delay_ms: int = 0, chunk: int = 0, netif: int = NETIF_ETH,
             reply: bytes | None = None) -> None:
        """Append one frame. reply is the application answer that the
        harness reads right after this record, when the frame delivers data
        to one of its applications."""
        frame = bytes(pkt)
        entry = {
            "offset": len(self.data),
            "delay_ms": delay_ms,
            "chunk": chunk,
            "netif": netif,
            "length": len(frame),
            "layers": layer_names(Ether(frame)),
            "summary": Ether(frame).summary(),
        }
        self.data += record(frame, delay_ms, chunk, netif)
        self.frames.append(frame)
        if reply is not None:
            entry["reply"] = {"offset": len(self.data), "length": len(reply)}
            self.data += app_reply(reply)
        self.pad_end = reply == b""
        self.records.append(entry)

    def input_bytes(self) -> bytes:
        """The seed as the harness reads it."""
        return bytes(self.data) + (b"\x00" if self.pad_end else b"")

    def trace(self) -> list[TraceFrame]:
        return self.harness.run(self.input_bytes(), self.frames)

    def sent(self) -> list[Packet]:
        """Frames lwIP sent after the last record, dissected."""
        last = len(self.frames) - 1
        return [Ether(f.data) for f in self.trace() if f.sent and f.after == last]

    def all_sent(self) -> list[Packet]:
        """Every frame lwIP sent during the whole input, dissected. Used when
        a reply comes out on a timer rather than straight after a record."""
        return [Ether(f.data) for f in self.trace() if f.sent]

    def expect(self, pred: Callable[[Packet], bool], what: str) -> Packet:
        """The first frame lwIP sent after the last record that matches."""
        sent = self.sent()
        for pkt in sent:
            if pred(pkt):
                return pkt
        listing = "\n".join("  " + p.summary() for p in sent) or "  nothing"
        raise SeedError(f"expected {what} from lwIP ({self.harness.flavor}), it sent:\n{listing}")


def layer_names(pkt: Packet) -> list[str]:
    """Names of the layers scapy dissects, outermost first."""
    names = []
    layer = pkt
    while not isinstance(layer, NoPayload):
        names.append(type(layer).__name__)
        layer = layer.payload
    return names


def find_boot(conv: Conversation, pred: Callable[[Packet], bool], what: str) -> Packet:
    for pkt in conv.boot_sent:
        if pred(pkt):
            return pkt
    raise SeedError(f"expected {what} in the boot trace ({conv.harness.flavor})")


def from_peer() -> Ether:
    return Ether(src=MAC_PEER, dst=MAC_FZ)


def mac_bytes(mac: str) -> bytes:
    return bytes.fromhex(mac.replace(":", ""))


def dhcp_type(pkt: Packet) -> int | None:
    """The DHCPv4 message type option (1 discover, 2 offer, 3 request, 5 ack)."""
    if DHCP not in pkt:
        return None
    for opt in pkt[DHCP].options:
        if isinstance(opt, tuple) and opt[0] == "message-type":
            return opt[1]
    return None


# Router addresses for the IPv6 autoconfiguration seeds.
LL_ROUTER = LL_PEER  # the RA comes from the peer host, which we answer


def dhcp6_server_message(flavor: str, trid: int, client_duid: Packet | None) -> Packet:
    """A DHCPv6 server message for dhcp6_recv to parse. The stateful client
    on the NXP fork expects an Advertise with an address, the stateless
    client on upstream a Reply with DNS servers."""
    if client_duid is None:
        client_duid = DUID_LL(lladdr=MAC_PEER)
    server_id = DHCP6OptServerId(duid=DUID_LL(lladdr=MAC_PEER))
    base = (Ether(src=MAC_PEER, dst=MAC_FZ) / IPv6(src=LL_PEER, dst=LL_FZ, hlim=255) /
            UDP(sport=547, dport=546))
    if flavor == "nxp":
        return (base / DHCP6_Advertise(trid=trid) /
                DHCP6OptClientId(duid=client_duid) / server_id /
                DHCP6OptIA_NA(iaid=1, T1=3600, T2=5400,
                              ianaopts=[DHCP6OptIAAddress(addr="2001:db8:1::200",
                                                          preflft=14400, validlft=86400)]) /
                DHCP6OptDNSServers(dnsservers=["2001:db8::53"]))
    return (base / DHCP6_Reply(trid=trid) /
            DHCP6OptClientId(duid=client_duid) / server_id /
            DHCP6OptDNSServers(dnsservers=["2001:db8::53"]))


# ------------------------------------------------------------------ seeds
# Each seed function drives one conversation. Registered in SEEDS below.


def seed_arp_request(c: Conversation) -> None:
    """ARP request for the harness address from an unknown host."""
    c.send(Ether(src=MAC_OTHER, dst=MAC_BROADCAST) /
           ARP(op="who-has", hwsrc=MAC_OTHER, psrc=IP_OTHER, hwdst="00:00:00:00:00:00", pdst=IP_FZ))
    c.expect(lambda p: ARP in p and p[ARP].op == 2 and p[ARP].pdst == IP_OTHER, "an ARP reply")


def seed_icmp_echo(c: Conversation) -> None:
    """ICMP echo request from the peer, answered with an echo reply."""
    c.send(from_peer() / IP(src=IP_PEER, dst=IP_FZ, id=0x0101) /
           ICMP(type="echo-request", id=0x4c57, seq=1) / Raw(b"lwip-fuzz echo payload"))
    c.expect(lambda p: ICMP in p and p[ICMP].type == 0, "an ICMP echo reply")


def seed_tcp_server_session(c: Conversation) -> None:
    """Full TCP session with the server on port 80: handshake, a request
    with an application reply, and a close started by the peer."""
    sport, seq = 40000, 0x10000
    c.send(from_peer() / IP(src=IP_PEER, dst=IP_FZ, id=0x0201) /
           TCP(sport=sport, dport=PORT_TCP_SERVER, flags="S", seq=seq, window=65535,
               options=peer_tcp_options(1000, 0)))
    synack = c.expect(lambda p: TCP in p and p[TCP].flags == "SA", "a SYN-ACK")
    iss = synack[TCP].seq
    ts = tcp_timestamp(synack)
    ts_ecr = ts[0] if ts else 0
    request = b"GET / HTTP/1.0\r\nHost: lwipfuzz.local\r\n\r\n"
    response = b"HTTP/1.0 200 OK\r\nContent-Length: 2\r\n\r\nok"
    c.send(from_peer() / IP(src=IP_PEER, dst=IP_FZ, id=0x0202) /
           TCP(sport=sport, dport=PORT_TCP_SERVER, flags="PA", seq=seq + 1, ack=iss + 1, window=502,
               options=[("NOP", None), ("NOP", None), ("Timestamp", (1001, ts_ecr))]) / Raw(request),
           reply=response)
    data = c.expect(lambda p: TCP in p and len(p[TCP].payload) > 0, "the application reply")
    ts = tcp_timestamp(data)
    ts_ecr = ts[0] if ts else ts_ecr
    peer_seq = seq + 1 + len(request)
    their_next = data[TCP].seq + len(data[TCP].payload)
    c.send(from_peer() / IP(src=IP_PEER, dst=IP_FZ, id=0x0203) /
           TCP(sport=sport, dport=PORT_TCP_SERVER, flags="FA", seq=peer_seq, ack=their_next, window=502,
               options=[("NOP", None), ("NOP", None), ("Timestamp", (1002, ts_ecr))]))
    fin = c.expect(lambda p: TCP in p and "F" in p[TCP].flags, "a FIN")
    ts = tcp_timestamp(fin)
    ts_ecr = ts[0] if ts else ts_ecr
    c.send(from_peer() / IP(src=IP_PEER, dst=IP_FZ, id=0x0204) /
           TCP(sport=sport, dport=PORT_TCP_SERVER, flags="A", seq=peer_seq + 1, ack=fin[TCP].seq + 1,
               window=502, options=[("NOP", None), ("NOP", None), ("Timestamp", (1003, ts_ecr))]))


def seed_tcp_client_session(c: Conversation) -> None:
    """Answer the SYN that the harness TCP client sent during the boot, then
    exchange data both ways and close."""
    syn = find_boot(c, lambda p: TCP in p and p[TCP].flags == "S" and p[TCP].dport == PORT_TCP_SERVER,
                    "the TCP client SYN")
    cport, iss = syn[TCP].sport, syn[TCP].seq
    ts = tcp_timestamp(syn)
    ts_ecr = ts[0] if ts else 0
    seq = 0x20000
    hello = b"HELO lwip-fuzz client\r\n"
    c.send(from_peer() / IP(src=IP_PEER, dst=IP_FZ, id=0x0301) /
           TCP(sport=PORT_TCP_SERVER, dport=cport, flags="SA", seq=seq, ack=iss + 1, window=65535,
               options=peer_tcp_options(2000, ts_ecr)),
           reply=hello)
    data = c.expect(lambda p: TCP in p and len(p[TCP].payload) > 0, "the client's first data")
    ts = tcp_timestamp(data)
    ts_ecr = ts[0] if ts else ts_ecr
    their_next = data[TCP].seq + len(data[TCP].payload)
    answer = b"250 hello lwip-fuzz\r\n"
    # The application answers with length 0, which makes it close the
    # connection, so lwIP sends a FIN.
    c.send(from_peer() / IP(src=IP_PEER, dst=IP_FZ, id=0x0302) /
           TCP(sport=PORT_TCP_SERVER, dport=cport, flags="PA", seq=seq + 1, ack=their_next, window=502,
               options=[("NOP", None), ("NOP", None), ("Timestamp", (2001, ts_ecr))]) / Raw(answer),
           reply=b"")
    fin = c.expect(lambda p: TCP in p and "F" in p[TCP].flags, "a FIN")
    ts = tcp_timestamp(fin)
    ts_ecr = ts[0] if ts else ts_ecr
    c.send(from_peer() / IP(src=IP_PEER, dst=IP_FZ, id=0x0303) /
           TCP(sport=PORT_TCP_SERVER, dport=cport, flags="FA", seq=seq + 1 + len(answer),
               ack=fin[TCP].seq + 1, window=502,
               options=[("NOP", None), ("NOP", None), ("Timestamp", (2002, ts_ecr))]))
    c.expect(lambda p: TCP in p and p[TCP].flags == "A", "the ACK of our FIN")


def seed_udp_server(c: Conversation) -> None:
    """Datagram to the UDP server on port 161, answered by the application."""
    c.send(from_peer() / IP(src=IP_PEER, dst=IP_FZ, id=0x0401) /
           UDP(sport=50161, dport=PORT_UDP_SERVER) / Raw(b"ping from the peer"),
           reply=b"pong from lwip")
    c.expect(lambda p: UDP in p and p[UDP].sport == PORT_UDP_SERVER and p[UDP].dport == 50161,
             "the UDP server reply")


def seed_udp_client(c: Conversation) -> None:
    """Answer to the datagram that the harness UDP client sent during the
    boot, answered again by the application."""
    hello = find_boot(c, lambda p: UDP in p and p[UDP].dport == PORT_UDP_SERVER and IP in p,
                      "the UDP client datagram")
    cport = hello[UDP].sport
    c.send(from_peer() / IP(src=IP_PEER, dst=IP_FZ, id=0x0501) /
           UDP(sport=PORT_UDP_SERVER, dport=cport) / Raw(b"hello back"),
           reply=b"and hello again")
    c.expect(lambda p: UDP in p and p[UDP].sport == cport, "the UDP client reply")


def seed_dns_answers(c: Conversation) -> None:
    """ARP reply from the gateway, which releases the two DNS queries that
    wait in the ARP queue, then an answer to each query."""
    c.send(Ether(src=MAC_GW, dst=MAC_FZ) /
           ARP(op="is-at", hwsrc=MAC_GW, psrc=IP_GW, hwdst=MAC_FZ, pdst=IP_FZ))
    sent = c.sent()
    queries = [p for p in sent if DNS in p and p[DNS].qr == 0 and p[IP].dst == IP_GW]
    if len(queries) != 2:
        raise SeedError(f"expected 2 DNS queries after the ARP reply, got {len(queries)}")
    for i, q in enumerate(queries):
        question = q[DNS].qd[0]
        name = question.qname.decode()
        if question.qtype == 1 and name == DNS_NAME_A:
            answer = DNSRR(rrname=name, type="A", rclass="IN", ttl=300, rdata=DNS_ANSWER_A)
        elif question.qtype == 28 and name == DNS_NAME_AAAA:
            answer = DNSRR(rrname=name, type="AAAA", rclass="IN", ttl=300, rdata=DNS_ANSWER_AAAA)
        else:
            raise SeedError(f"unexpected DNS question {question.summary()}")
        c.send(Ether(src=MAC_GW, dst=MAC_FZ) / IP(src=IP_GW, dst=IP_FZ, id=0x0601 + i) /
               UDP(sport=53, dport=q[UDP].sport) /
               DNS(id=q[DNS].id, qr=1, rd=1, ra=1,
                   qd=[DNSQR(qname=name, qtype=question.qtype, qclass="IN")], an=[answer]))


def seed_icmp6_echo(c: Conversation) -> None:
    """ICMPv6 echo request to the link-local address. lwIP does not know the
    peer's MAC yet, so it asks with a Neighbor Solicitation, which the peer
    answers. Then the queued echo reply goes out."""
    c.send(from_peer() / IPv6(src=LL_PEER, dst=LL_FZ, hlim=64) /
           ICMPv6EchoRequest(id=0x4c57, seq=1, data=b"lwip-fuzz echo6 payload"))
    c.expect(lambda p: ICMPv6ND_NS in p and p[ICMPv6ND_NS].tgt == LL_PEER, "a Neighbor Solicitation")
    c.send(from_peer() / IPv6(src=LL_PEER, dst=LL_FZ, hlim=255) /
           ICMPv6ND_NA(R=0, S=1, O=1, tgt=LL_PEER) / ICMPv6NDOptDstLLAddr(lladdr=MAC_PEER))
    c.expect(lambda p: ICMPv6EchoReply in p, "the queued ICMPv6 echo reply")


def seed_icmp_frag(c: Conversation) -> None:
    """A large ICMP echo request split into two IPv4 fragments. lwIP must
    reassemble them (ip4_reass) before it can answer."""
    base = (IP(src=IP_PEER, dst=IP_FZ, id=0x3344) /
            ICMP(type="echo-request", id=0x4c57, seq=7) / Raw(bytes(range(200))))
    frags = fragment(base, fragsize=120)  # 120 payload bytes -> two fragments
    if len(frags) != 2:
        raise SeedError(f"expected 2 IPv4 fragments, scapy made {len(frags)}")
    c.send(from_peer() / frags[0])
    c.send(from_peer() / frags[1])
    c.expect(lambda p: ICMP in p and p[ICMP].type == 0, "an ICMP echo reply after reassembly")


def seed_icmp6_frag(c: Conversation) -> None:
    """A large ICMPv6 echo request split into two IPv6 fragments. lwIP must
    reassemble them (ip6_reass), then it solicits the peer and answers."""
    base = (IPv6(src=LL_PEER, dst=LL_FZ, hlim=64) /
            IPv6ExtHdrFragment(id=0x0abc) /
            ICMPv6EchoRequest(id=0x4c57, seq=8, data=bytes(range(200))))
    frags = fragment6(base, 160)  # fragment size in bytes -> two fragments
    if len(frags) != 2:
        raise SeedError(f"expected 2 IPv6 fragments, scapy made {len(frags)}")
    c.send(from_peer() / frags[0])
    c.send(from_peer() / frags[1])
    c.expect(lambda p: ICMPv6ND_NS in p and p[ICMPv6ND_NS].tgt == LL_PEER,
             "a Neighbor Solicitation after reassembly")
    c.send(from_peer() / IPv6(src=LL_PEER, dst=LL_FZ, hlim=255) /
           ICMPv6ND_NA(R=0, S=1, O=1, tgt=LL_PEER) / ICMPv6NDOptDstLLAddr(lladdr=MAC_PEER))
    c.expect(lambda p: ICMPv6EchoReply in p, "the queued ICMPv6 echo reply")


def seed_igmp_query(c: Conversation) -> None:
    """An IGMPv2 general membership query from the router. lwIP has joined the
    mDNS group during boot, so igmp_input parses the query and schedules a
    report."""
    query = IP(src=IP_GW, dst="224.0.0.1", ttl=1, tos=0xc0) / IGMP(type=0x11, mrcode=100)
    query = query.__class__(bytes(query))  # let scapy fill the IGMP checksum
    c.send(Ether(src=MAC_GW, dst="01:00:5e:00:00:01") / query)


def seed_mld_query(c: Conversation) -> None:
    """An MLDv1 general query from the router, with the router alert hop by
    hop option and hop limit 1, which mld6_input requires."""
    c.send(Ether(src=MAC_GW, dst="33:33:00:00:00:01") /
           IPv6(src=LL_PEER, dst="ff02::1", hlim=1) /
           IPv6ExtHdrHopByHop(options=[RouterAlert(value=0)]) /
           ICMPv6MLQuery(mrd=10000, mladdr="::"))


def seed_mdns_query(c: Conversation) -> None:
    """A unicast-response mDNS query for the responder's own name, which
    makes the responder (mdns_recv) send an answer."""
    c.send(Ether(src=MAC_OTHER, dst="01:00:5e:00:00:fb") /
           IP(src=IP_OTHER, dst="224.0.0.251", ttl=255) /
           UDP(sport=5353, dport=5353) /
           DNS(qr=0, qd=[DNSQR(qname="lwipfuzz.local", qtype="A", qclass=0x8001)]))
    c.expect(lambda p: UDP in p and p[UDP].dport == 5353 and DNS in p and p[DNS].ancount > 0,
             "an mDNS answer from the responder")


def seed_dhcpv4(c: Conversation) -> None:
    """A DHCPv4 lease on interface "dh". The boot started the client, so a
    DHCPDISCOVER is already out. Offer a lease, then acknowledge the request
    the client makes. Exercises dhcp_recv."""
    discover = find_boot(c, lambda p: BOOTP in p and p[IP].dst == "255.255.255.255" and
                         dhcp_type(p) == 1, "the DHCPDISCOVER on interface dh")
    xid = discover[BOOTP].xid
    offered = "172.30.115.200"
    offer = (Ether(src=MAC_GW, dst=MAC_DH) / IP(src=IP_GW, dst="255.255.255.255") /
             UDP(sport=67, dport=68) /
             BOOTP(op=2, xid=xid, yiaddr=offered, siaddr=IP_GW, chaddr=mac_bytes(MAC_DH)) /
             DHCP(options=[("message-type", "offer"), ("server_id", IP_GW),
                           ("subnet_mask", "255.255.255.0"), ("router", IP_GW),
                           ("lease_time", 3600), "end"]))
    c.send(offer, netif=NETIF_DHCP)
    request = c.expect(lambda p: BOOTP in p and dhcp_type(p) == 3,
                       "a DHCPREQUEST for the offered lease")
    ack = (Ether(src=MAC_GW, dst=MAC_DH) / IP(src=IP_GW, dst="255.255.255.255") /
           UDP(sport=67, dport=68) /
           BOOTP(op=2, xid=request[BOOTP].xid, yiaddr=offered, siaddr=IP_GW, chaddr=mac_bytes(MAC_DH)) /
           DHCP(options=[("message-type", "ack"), ("server_id", IP_GW),
                         ("subnet_mask", "255.255.255.0"), ("router", IP_GW),
                         ("lease_time", 3600), "end"]))
    c.send(ack, netif=NETIF_DHCP)


def seed_router_advert(c: Conversation) -> None:
    """A Router Advertisement with a prefix, MTU and source link-layer
    address, and the managed and other-config flags set, which drives nd6's
    RA parser and starts DHCPv6. After a short delay the client sends its
    DHCPv6 message, which is answered, so dhcp6_recv parses the reply."""
    ra = (Ether(src=MAC_PEER, dst="33:33:00:00:00:01") /
          IPv6(src=LL_PEER, dst="ff02::1", hlim=255) /
          ICMPv6ND_RA(chlim=64, M=1, O=1, routerlifetime=1800) /
          ICMPv6NDOptSrcLLAddr(lladdr=MAC_PEER) /
          ICMPv6NDOptMTU(mtu=1500) /
          ICMPv6NDOptPrefixInfo(prefixlen=64, L=1, A=1, validlifetime=86400,
                                preferredlifetime=14400, prefix="2001:db8:1::"))
    c.send(ra)
    # The client sends its DHCPv6 message on a timer. Advance the clock with a
    # harmless ARP request so the message goes out, then find it in the trace.
    c.send(Ether(src=MAC_OTHER, dst=MAC_BROADCAST) /
           ARP(op="who-has", hwsrc=MAC_OTHER, psrc=IP_OTHER, hwdst="00:00:00:00:00:00", pdst=IP_FZ),
           delay_ms=2000)
    solicit = next((p for p in c.all_sent() if UDP in p and p[UDP].dport == 547), None)
    trid = solicit[UDP].payload.trid if solicit is not None else 0x112233
    client_duid = (solicit[DHCP6OptClientId].duid
                   if solicit is not None and DHCP6OptClientId in solicit else None)
    c.send(dhcp6_server_message(c.harness.flavor, trid, client_duid))


@dataclass(frozen=True)
class SeedSpec:
    name: str
    build: Callable[[Conversation], None]
    flavors: tuple[str, ...] = FLAVORS

    @property
    def description(self) -> str:
        return " ".join((self.build.__doc__ or "").split())


SEEDS = (
    SeedSpec("arp-request", seed_arp_request),
    SeedSpec("icmp-echo", seed_icmp_echo),
    SeedSpec("tcp-server-session", seed_tcp_server_session),
    SeedSpec("tcp-client-session", seed_tcp_client_session),
    SeedSpec("udp-server", seed_udp_server),
    SeedSpec("udp-client", seed_udp_client),
    SeedSpec("dns-answers", seed_dns_answers),
    SeedSpec("icmp6-echo", seed_icmp6_echo),
    SeedSpec("icmp-frag", seed_icmp_frag),
    SeedSpec("icmp6-frag", seed_icmp6_frag),
    SeedSpec("igmp-query", seed_igmp_query),
    SeedSpec("mld-query", seed_mld_query),
    SeedSpec("mdns-query", seed_mdns_query),
    SeedSpec("dhcpv4-lease", seed_dhcpv4),
    SeedSpec("router-advert-dhcpv6", seed_router_advert),
)


# ------------------------------------------------------------------ main


def generate(flavors: list[str], workdir: Path) -> list[dict]:
    harnesses = {f: Harness(f, workdir / f) for f in flavors}
    entries = []
    for spec in SEEDS:
        results: dict[bytes, tuple[list[str], list[dict]]] = {}
        for flavor in spec.flavors:
            if flavor not in harnesses:
                continue
            conv = Conversation(harnesses[flavor])
            spec.build(conv)
            conv.trace()  # the complete seed must replay cleanly too
            data = conv.input_bytes()
            results.setdefault(data, ([], conv.records))[0].append(flavor)
        for data, (made_for, records) in results.items():
            suffix = "" if len(results) == 1 else "." + "-".join(made_for)
            entries.append({
                "file": f"{spec.name}{suffix}.bin",
                "seed": spec.name,
                "description": spec.description,
                "flavors": made_for,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "records": records,
                "_data": data,
            })
        print(f"{spec.name}: {len(results)} file(s) for {sum(len(v[0]) for v in results.values())} tree(s)")
    return entries


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=ROOT / "corpus" / "seed")
    parser.add_argument("--manifest", type=Path, default=ROOT / "corpus" / "seed-manifest.json")
    parser.add_argument("--flavor", action="append", choices=FLAVORS,
                        help="lwIP tree to generate for (repeatable, default: all)")
    parser.add_argument("--workdir", type=Path, default=ROOT / "build" / "gen_seeds")
    args = parser.parse_args()
    flavors = args.flavor or list(FLAVORS)

    try:
        entries = generate(flavors, args.workdir)
    except SeedError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1

    args.out.mkdir(parents=True, exist_ok=True)
    wanted = {e["file"] for e in entries}
    for stale in args.out.glob("*.bin"):
        if stale.name not in wanted:
            stale.unlink()
    for e in entries:
        (args.out / e["file"]).write_bytes(e.pop("_data"))
    manifest = {
        "generator": "tools/gen_seeds.py",
        "format": "docs/harness.md",
        "flavors": flavors,
        "seeds": entries,
    }
    args.manifest.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"wrote {len(entries)} seed file(s) to {args.out} and {args.manifest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
