#!/usr/bin/env python3
"""Check android.sql with a local synthetic Perfetto trace (perfetto==0.59.1)."""
import argparse
import csv
from pathlib import Path
import subprocess
import tempfile

from perfetto.protos.perfetto.trace.perfetto_trace_pb2 import Trace


def fixture(energy):
    trace = Trace()
    tree = trace.packet.add(timestamp=10**9, trusted_packet_sequence_id=1).process_tree
    for pid, name in [(221, "org.proofkit.app.vpnflowpixel356:vpn"), (301, "system_server")]:
        tree.processes.add(pid=pid, ppid=1, uid=10001).cmdline.append(name)
        tree.threads.add(tid=pid, tgid=pid, name="fixture" if pid == 221 else "system")
    for i, reading in enumerate(energy):
        rails = trace.packet.add(timestamp=(i + 1)*10**9, trusted_packet_sequence_id=2).power_rails
        if not i:
            rails.rail_descriptor.add(index=1, rail_name="S1M_VDD_MODEM",
                                      subsys_name="modem", sampling_rate=1000)
        rails.energy_data.add(index=1, timestamp_ms=1000*(i+1), energy=reading)
    events = trace.packet.add(trusted_packet_sequence_id=3).ftrace_events
    events.cpu = 0

    def switch(ms, src, dst):
        sw = events.event.add(timestamp=10**9 + ms*10**6, pid=src).sched_switch
        sw.prev_pid, sw.prev_prio, sw.prev_state = src, 120, 1
        sw.prev_comm = "fixture" if src == 221 else "system"
        sw.next_pid, sw.next_prio = dst, 120
        sw.next_comm = "fixture" if dst == 221 else "system"

    switch(1, 0, 221)
    switch(3, 221, 301)
    wake = events.event.add(timestamp=1005000000, pid=301).sched_waking
    wake.pid, wake.comm, wake.target_cpu, wake.prio = 221, "fixture", 0, 120
    switch(6, 301, 221)
    switch(11, 221, 301)
    return trace.SerializeToString()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("processor", help="Path to Perfetto trace_processor 59.1")
    args = parser.parse_args()
    sql = Path(__file__).with_name("android.sql")
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "trace.pb"
        for readings in ([1000, 251000, 501000], [1000, 101000, 501000], []):
            path.write_bytes(fixture(readings))
            result = subprocess.check_output(
                [args.processor, "query", "--quiet", "--format", "csv", "-f", sql, path], text=True)
            rows = [r for r in csv.reader(result.splitlines()) if r]
            cpu, = [r for r in rows if r[0] == "Obhodus"]
            if list(map(float, cpu[-3:])) != [7, 2, 1]:
                raise RuntimeError("Incorrect CPU time, slices or wake count")
            rail = [r for r in rows if len(r) == 6 and r[1] == "S1M_VDD_MODEM"]
            if not readings:
                if rail:
                    raise RuntimeError("Unexpected power reading")
            elif len(rail) != 1 or list(map(float, rail[0][-3:])) != [2, .5, 250]:
                raise RuntimeError("Incorrect rail coverage, joules or mW")
    print("OBHODUS_330_TRACE_FIXTURES PASS")


if __name__ == "__main__":
    main()
