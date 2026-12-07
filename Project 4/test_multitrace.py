#!/usr/bin/env python3
"""Deterministic tests for CS352 MultiTrace (no outbound network required)."""
import contextlib
import io
import json
import socket
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import multitrace_starter as mt

HERE = Path(__file__).resolve().parent


class MultiTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces = json.loads((HERE / "sample_traces.json").read_text())["traces"]

    def test_01_socket_options(self):
        sock = Mock()
        mt.configure_probe_socket(sock, 3)
        sock.setsockopt.assert_any_call(socket.IPPROTO_IP, socket.IP_TTL, 3)
        sock.setsockopt.assert_any_call(socket.IPPROTO_IP, mt.IP_RECVERR, 1)

    def test_02_parse_time_exceeded(self):
        # Linux extended error (native endian) + sockaddr_in IPv4 offender.
        ext = struct.pack("=IBBBBII", 113, 2, 11, 0, 0, 0, 0)
        offender = struct.pack("=H", socket.AF_INET) + b"\x00\x00" + socket.inet_aton("192.0.2.1") + b"\x00" * 8
        parsed = mt.parse_icmp_error([(socket.IPPROTO_IP, mt.IP_RECVERR, ext + offender)])
        self.assertEqual(parsed, {"ip": "192.0.2.1", "icmp_type": 11, "icmp_code": 0})

    def test_03_parse_ignores_wrong_origin_and_short_data(self):
        ext = struct.pack("=IBBBBII", 113, 1, 3, 3, 0, 0, 0)
        offender = struct.pack("=H", socket.AF_INET) + b"\x00\x00" + socket.inet_aton("192.0.2.1") + b"\x00" * 8
        self.assertIsNone(mt.parse_icmp_error([(socket.IPPROTO_IP, mt.IP_RECVERR, ext + offender)]))
        self.assertIsNone(mt.parse_icmp_error([(socket.IPPROTO_IP, mt.IP_RECVERR, b"abc")]))
        self.assertIsNone(mt.parse_icmp_error([]))

    def test_04_statistics_ignore_timeouts(self):
        hop = self.traces[0]["hops"][1]
        s = mt.summarize_hop(hop)
        self.assertEqual(s["routers"], ["192.0.2.2"])
        self.assertEqual(s["responses"], 2)
        self.assertEqual(s["probe_count"], 3)
        self.assertAlmostEqual(s["reply_rate"], 0.667)
        self.assertEqual(s["min_rtt_ms"], 4)
        self.assertEqual(s["median_rtt_ms"], 5)
        self.assertEqual(s["max_rtt_ms"], 6)

    def test_05_no_reply_is_unknown(self):
        s = mt.summarize_hop(self.traces[0]["hops"][2])
        self.assertEqual(s["routers"], [])
        self.assertEqual(s["reply_rate"], 0)
        self.assertIsNone(s["median_rtt_ms"])

    def test_06_shared_prefix_and_difference(self):
        a, b, c = self.traces
        ab = mt.compare_destinations(a, b)
        bc = mt.compare_destinations(b, c)
        self.assertEqual(ab["shared_observed_prefix_hops"], 2)
        self.assertEqual(ab["first_observed_difference_ttl"], 4)
        self.assertEqual(bc["shared_observed_prefix_hops"], 1)
        self.assertEqual(bc["first_observed_difference_ttl"], 2)

    def test_07_nonresponse_never_means_a_different_router(self):
        a, b, _ = self.traces
        comparison = mt.compare_destinations(a, b)
        self.assertEqual(comparison["per_hop"][2]["status"], "unknown")
        self.assertIsNone(comparison["per_hop"][2]["median_delta_ms"])

    def test_08_trace_stops_only_for_destination_port_unreachable(self):
        def probe(ip, rtt, t, c):
            return {"ip": ip, "rtt_ms": rtt, "icmp_type": t, "icmp_code": c}
        tracer = mt.UDPTracer(max_hops=5, probes=2, timeout=0.2)
        # First false port-unreachable is from another host, not destination.
        fakes = [probe("192.0.2.1", 1, 3, 3), mt.blank_result(),
                 probe("127.0.0.1", 2, 3, 3), probe("127.0.0.1", 3, 3, 3)]
        with patch.object(tracer, "send_probe", side_effect=fakes) as send:
            run = tracer.trace_destination("127.0.0.1")
        self.assertTrue(run["reached"])
        self.assertEqual(len(run["hops"]), 2)
        self.assertEqual(send.call_count, 4)

    def test_09_offline_main_exports_all_three_comparisons(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "out.json"
            with contextlib.redirect_stdout(io.StringIO()) as stream:
                mt.main(["--fixture", str(HERE / "sample_traces.json"), "--output", str(dest)])
            data = json.loads(dest.read_text())
            self.assertTrue(data["synthetic"])
            self.assertEqual(len(data["traces"]), 3)
            self.assertEqual(len(data["comparisons"]), 3)
            self.assertIn("SYNTHETIC", stream.getvalue().upper())

    def test_10_identical_synthetic_routes(self):
        a = self.traces[0]
        comparison = mt.compare_destinations(a, a)
        # A's silent TTL=3 terminates its consecutive verified shared prefix.
        self.assertEqual(comparison["shared_observed_prefix_hops"], 2)
        self.assertIsNone(comparison["first_observed_difference_ttl"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
