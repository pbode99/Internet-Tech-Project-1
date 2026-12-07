# CS352 Project 4 

Read **Project 04.pdf** first.

## Included files

- `Project 04.pdf` - assignment instructions, including required live Wireshark capture on Rutgers `rlab5`.
- `multitrace_starter.py` - starter code; complete TODO 1-5.
- `test_multitrace.py` - unit tests. Tests fail until you implement the TODOs.
- `sample_traces.json` - synthetic router-observation data for **offline algorithm testing only** (not a packet capture).

## Testing your implementation

On a Linux iLab host, after you complete the starter:

```bash
python3 -m unittest -v test_multitrace.py
python3 multitrace_starter.py --fixture sample_traces.json --output offline.json
python3 multitrace_starter.py 127.0.0.1 --max-hops 3 --probes 1 --timeout 0.5
python3 multitrace_starter.py --max-hops 15 --probes 3 --timeout 1.0 --output results.json
```

The Python traceroute uses Linux UDP sockets and `IP_RECVERR` and does not require root.

## Live Wireshark capture (required, on `rlab5`)

1. On `rlab5`, start Wireshark and capture on the outgoing-network interface (or `any` if available). You can optionally set capture filter `icmp or (udp dst portrange 33434-34000)`.
2. In **another terminal on the same `rlab5` machine**, run:

   ```bash
   python3 multitrace_starter.py www.rutgers.edu --max-hops 15 --probes 3 --timeout 1.0 --output capture_trace.json
   ```

3. Stop the capture. Inspect with display filter `icmp || udp`; save *only your relevant experiment packets* as `multitrace_capture.pcapng` (or `.pcap`).
4. If there is no ICMP Port Unreachable packet, capture the loopback interface (`lo`) on `rlab5` while running:

   ```bash
   python3 multitrace_starter.py 127.0.0.1 --max-hops 3 --probes 1 --timeout 0.5
   ```

   Save `multitrace_loopback.pcapng` and use it for Question 9. Both captures must be your own.

## Submit

- Completed `multitrace_starter.py`
- `results.json` from the three-destination live run, plus terminal output evidence
- `offline.json` produced from `sample_traces.json`
- `report.pdf` with all nine questions answered, including frame references and Wireshark evidence
- `multitrace_capture.pcapng` (or `.pcap`) from **your live capture on `rlab5`**
- `multitrace_loopback.pcapng` (or `.pcap`) if used for Question 9


