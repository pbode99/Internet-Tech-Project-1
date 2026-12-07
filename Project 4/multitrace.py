#!/usr/bin/env python3
"""CS352 Project 4: MultiTrace - Linux IPv4 UDP traceroute across destinations.

Typical use: python3 multitrace_starter.py --max-hops 6 --probes 1 --timeout 0.5
Offline use: python3 multitrace_starter.py --fixture sample_traces.json
"""
import argparse
import json
import select
import socket
import statistics
import struct
import sys
import time
from itertools import combinations

# Some Python builds on Linux omit IP_RECVERR even though Linux supports it.
IP_RECVERR = getattr(socket, "IP_RECVERR", 11)
MSG_ERRQUEUE = getattr(socket, "MSG_ERRQUEUE", 0x2000)
ICMP_TIME_EXCEEDED = 11
ICMP_DEST_UNREACHABLE = 3
ICMP_PORT_UNREACHABLE = 3
SO_EE_ORIGIN_ICMP = 2

DEFAULT_TARGETS = ["www.rutgers.edu", "www.princeton.edu", "www.google.com"]


def blank_result():
    return {"ip": None, "rtt_ms": None, "icmp_type": None, "icmp_code": None}


def configure_probe_socket(sock, ttl):
    """TODO 1: Set IPv4 TTL and enable the Linux error queue."""
    # TODO 1: complete the function.
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_TTL, ttl)
    sock.setsockopt(socket.IPPROTO_IP, IP_RECVERR, 1)
    # raise NotImplementedError("TODO 1: configure_probe_socket")

def parse_icmp_error(ancdata):
    """TODO 2: Decode Linux sock_extended_err + offender sockaddr_in.

    Return {'ip': IPv4, 'icmp_type': int, 'icmp_code': int}, or None.
    See `man 7 ip` and `man 7 recvmsg`. Only accept ICMP-origin errors.
    """
    # TODO 2: complete the function.
    # raise NotImplementedError("TODO 2: parse_icmp_error")
    for cmsg_level, cmsg_type, cmsg_data in ancdata:
        if cmsg_level != socket.IPPROTO_IP or cmsg_type != IP_RECVERR:
            continue
        # Need at least 16 bytes (sock_extended_err) + 8 bytes (family, port, IPv4 addr)
        if len(cmsg_data) < 24:
            continue

        ee_errno, ee_origin, ee_type, ee_code, _pad, _info, _data = struct.unpack(
            "=IBBBBII", cmsg_data[:16]
        )
        if ee_origin != SO_EE_ORIGIN_ICMP:
            continue

        sin_family, _sin_port, sin_addr = struct.unpack("=HH4s", cmsg_data[16:24])
        if sin_family != socket.AF_INET:
            continue

        return {
            "ip": socket.inet_ntoa(sin_addr),
            "icmp_type": ee_type,
            "icmp_code": ee_code,
        }
    return None

class UDPTracer:
    """Send unprivileged UDP probes and read Linux ICMP socket error queue."""

    def __init__(self, max_hops=12, probes=3, timeout=1.0, first_port=33434):
        if not (1 <= max_hops <= 30):
            raise ValueError("max_hops must be between 1 and 30")
        if not (1 <= probes <= 5):
            raise ValueError("probes must be between 1 and 5")
        if not (0.05 <= timeout <= 10.0):
            raise ValueError("timeout must be between 0.05 and 10 seconds")
        self.max_hops = max_hops
        self.probes = probes
        self.timeout = timeout
        self.next_port = first_port

    def send_probe(self, destination_ip, ttl):
        """Send one UDP datagram and obtain its ICMP response (or timeout)."""
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) as sock:
            configure_probe_socket(sock, ttl)
            # A fresh socket avoids confusing an old ICMP error with this probe.
            sock.bind(("", 0))
            dest_port = self.next_port
            self.next_port += 1
            if self.next_port > 65535:
                self.next_port = 33434
            # UDP probes use a high destination port, likely to be closed.
            payload = b"CS352-MULTITRACE"
            start = time.perf_counter()
            sock.sendto(payload, (destination_ip, dest_port))
            poller = select.poll()
            poller.register(sock, select.POLLERR)
            deadline = time.monotonic() + self.timeout
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return blank_result()
                if not poller.poll(max(1, int(remaining * 1000))):
                    continue
                try:
                    _payload, ancdata, _flags, _address = sock.recvmsg(
                        512, 512, MSG_ERRQUEUE | socket.MSG_DONTWAIT
                    )
                except (BlockingIOError, InterruptedError):
                    continue
                parsed = parse_icmp_error(ancdata)
                if parsed is not None:
                    parsed["rtt_ms"] = round((time.perf_counter() - start) * 1000, 3)
                    return parsed

    def trace_destination(self, destination):
        """TODO 3: Record increasing TTLs until reached or max hops.

        Example run format:
        {"destination": "example.com", "dest_ip": "93.184.215.14",
         "reached": False, "hops": [{"ttl":1,"probes":[...]}]}
        """
        # TODO 3: implement this function.
        # raise NotImplementedError("TODO 3: trace_destination")
        dest_ip = socket.gethostbyname(destination)
        hops = []
        reached = False

        for ttl in range(1, self.max_hops + 1):
            probes = []
            for _ in range(self.probes):
                result = self.send_probe(dest_ip, ttl)
                probes.append(result)
                if (
                    result["ip"] == dest_ip
                    and result["icmp_type"] == ICMP_DEST_UNREACHABLE
                    and result["icmp_code"] == ICMP_PORT_UNREACHABLE
                ):
                    reached = True
            hops.append({"ttl": ttl, "probes": probes})
            if reached:
                break

        return {
            "destination": destination,
            "dest_ip": dest_ip,
            "reached": reached,
            "hops": hops,
        }


def summarize_hop(hop):
    """TODO 4: Unique IPs, reply rate, min / median / max RTT.

    Example: [8ms, timeout, 12ms] -> rate 2/3, median 10ms.
    """
    # TODO 4: complete the function.
    # raise NotImplementedError("TODO 4: summarize_hop")
    probes = hop["probes"]
    probe_count = len(probes)
    routers = sorted({p["ip"] for p in probes if p["ip"] is not None})
    rtts = [p["rtt_ms"] for p in probes if p["rtt_ms"] is not None]
    responses = len(rtts)
    reply_rate = round(responses / probe_count, 3) if probe_count > 0 else 0.0

    if rtts:
        min_rtt_ms = round(min(rtts), 3)
        median_rtt_ms = round(statistics.median(rtts), 3)
        max_rtt_ms = round(max(rtts), 3)
    else:
        min_rtt_ms = None
        median_rtt_ms = None
        max_rtt_ms = None

    return {
        "routers": routers,
        "responses": responses,
        "probe_count": probe_count,
        "reply_rate": reply_rate,
        "min_rtt_ms": min_rtt_ms,
        "median_rtt_ms": median_rtt_ms,
        "max_rtt_ms": max_rtt_ms,
    }

def compare_destinations(left, right):
    """TODO 5: Compare observed router sets at matching TTL values.

    Prefix counts consecutive hops 1..N with nonempty IDENTICAL IP sets.
    Missing replies are UNKNOWN, not a confirmed routing difference.
    """
    # TODO 5: complete the function.
    # raise NotImplementedError("TODO 5: compare_destinations")
    left_by_ttl = {h["ttl"]: summarize_hop(h) for h in left["hops"]}
    right_by_ttl = {h["ttl"]: summarize_hop(h) for h in right["hops"]}
    common_ttls = sorted(set(left_by_ttl) & set(right_by_ttl))

    per_hop = []
    for ttl in common_ttls:
        l_sum = left_by_ttl[ttl]
        r_sum = right_by_ttl[ttl]
        l_set = set(l_sum["routers"])
        r_set = set(r_sum["routers"])

        if not l_set or not r_set:
            status = "unknown"
        elif l_set == r_set:
            status = "same"
        else:
            status = "different"

        if l_sum["median_rtt_ms"] is not None and r_sum["median_rtt_ms"] is not None:
            median_delta_ms = round(r_sum["median_rtt_ms"] - l_sum["median_rtt_ms"], 3)
        else:
            median_delta_ms = None

        per_hop.append({
            "ttl": ttl,
            "left_routers": l_sum["routers"],
            "right_routers": r_sum["routers"],
            "status": status,
            "median_delta_ms": median_delta_ms,
        })

    shared_prefix = 0
    expected_ttl = 1
    for entry in per_hop:
        if entry["ttl"] == expected_ttl and entry["status"] == "same":
            shared_prefix += 1
            expected_ttl += 1
        else:
            break

    first_diff_ttl = next(
        (entry["ttl"] for entry in per_hop if entry["status"] == "different"),
        None,
    )

    return {
        "left": left["destination"],
        "right": right["destination"],
        "shared_observed_prefix_hops": shared_prefix,
        "first_observed_difference_ttl": first_diff_ttl,
        "per_hop": per_hop,
    }

def print_trace(run):
    print(f"\nDestination: {run['destination']}  [{run['dest_ip']}]")
    print("TTL  Responding IPv4 address(es)          RTT each probe (ms)        Reply   Median")
    print("---  ---------------------------------  -------------------------  ------  ---------")
    for hop in run["hops"]:
        s = summarize_hop(hop)
        ips = ",".join(s["routers"]) or "*"
        rtts = ", ".join("*" if p["rtt_ms"] is None else f"{p['rtt_ms']:.2f}"
                         for p in hop["probes"])
        med = "*" if s["median_rtt_ms"] is None else f"{s['median_rtt_ms']:.2f}"
        print(f"{hop['ttl']:>3}  {ips:<33}  {rtts:<25}  {s['reply_rate']:>5.0%}    {med:>7}")
    print("Destination reached (ICMP port-unreachable):", "yes" if run["reached"] else "no")


def print_comparison(c):
    first = c["first_observed_difference_ttl"]
    print(f"  {c['left']} <-> {c['right']}: "
          f"shared observed prefix={c['shared_observed_prefix_hops']} hop(s), "
          f"first observed different hop={first if first is not None else 'not confirmed'}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="CS352 MultiTrace: unprivileged Linux IPv4 UDP traceroute across destinations"
    )
    parser.add_argument("destinations", nargs="*", help="One to three targets (default: three examples)")
    parser.add_argument("--max-hops", type=int, default=12)
    parser.add_argument("--probes", type=int, default=3, help="Probes per TTL (default 3)")
    parser.add_argument("--timeout", type=float, default=1.0, help="Seconds per probe (default 1)")
    parser.add_argument("--output", default="multitrace_results.json")
    parser.add_argument("--fixture", help="Analyze prerecorded SYNTHETIC data instead of sending packets")
    args = parser.parse_args(argv)
    if args.fixture:
        with open(args.fixture, "r", encoding="utf-8") as infile:
            example = json.load(infile)
        traces = example["traces"]
        print("OFFLINE SAMPLE - synthetic observations, not real network packets.")
    else:
        if sys.platform != "linux":
            parser.error("Live probes require Linux. Use --fixture on non-Linux systems.")
        targets = args.destinations or DEFAULT_TARGETS
        if not (1 <= len(targets) <= 3):
            parser.error("Provide one to three destination hostnames or IPv4 addresses.")
        try:
            tracer = UDPTracer(args.max_hops, args.probes, args.timeout)
            traces = []
            for target in targets:
                print(f"Tracing {target} ...", flush=True)
                traces.append(tracer.trace_destination(target))
        except (socket.gaierror, OSError, ValueError) as exc:
            parser.error(f"Cannot complete live probe: {exc}")
    for run in traces:
        print_trace(run)
    comparisons = [compare_destinations(a, b) for a, b in combinations(traces, 2)]
    if comparisons:
        print("\nPAIRWISE PATH OBSERVATIONS (not proof of routing changes):")
        for pair in comparisons:
            print_comparison(pair)
    out = {"synthetic": bool(args.fixture), "traces": traces, "comparisons": comparisons}
    with open(args.output, "w", encoding="utf-8") as outfile:
        json.dump(out, outfile, indent=2)
    print(f"\nSaved JSON results: {args.output}")
    if not args.fixture:
        print("Note: * means no ICMP response observed; do not interpret it as an absent router.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
