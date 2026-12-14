#!/usr/bin/env python3
"""Isolate KCP retransmissions in a local test fixture. Never change device settings."""
import argparse
import csv
from pathlib import Path
import replay


def insert(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise RuntimeError("Unexpected source layout " + str(path.name))
    path.write_text(text.replace(old, new))


def instrument(src):
    # Observe the lane before dequeue, without changing production timers.
    lane = src / "olc/olc-vp8channel/src/lane.rs"
    mark = "let Some(frame) = self.take_fresh(plane, now) else {"
    insert(lane, mark, """
        MAX_Q.fetch_max(plane.out.len(), std::sync::atomic::Ordering::Relaxed);
        if let Some(head) = plane.out.front() {
            MAX_NS.fetch_max(now - head.queued, std::sync::atomic::Ordering::Relaxed);
        }
        """ + mark)
    with lane.open("a") as out:
        out.write("""
/// Largest observed queue size in the replay.
pub static MAX_Q: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
/// Maximum observed queue age in the replay.
pub static MAX_NS: std::sync::atomic::AtomicI64 = std::sync::atomic::AtomicI64::new(0);
""")
    # Experimental variant for a single epoch in this simulation only.
    # Discard only a contiguous prefix of individually confirmed, single-PUSH
    # packets before admission. Do not remove ACKs, mixed packets, probes or
    # outstanding PUSHes. No production code, timers or receive windows change.
    kcp = src / "olc/olc-kcp/src/kcp.rs"
    with kcp.open("a") as out:
        out.write("""
impl Kcp {
    /// Is this single PUSH below the cumulative ACK in this fixture?
    pub fn replay_confirmed(&self, bytes: &[u8]) -> bool {
        if bytes.len() < IKCP_OVERHEAD || bytes[4] != IKCP_CMD_PUSH { return false; }
        let word = |i| u32::from_le_bytes(bytes[i..i+4].try_into().unwrap());
        word(0) == self.conv && word(20) as usize == bytes.len() - IKCP_OVERHEAD
            && itimediff(word(12), self.snd_una) < 0
    }
}
""")
    with lane.open("a") as out:
        out.write("""
/// Host fixture only, disabled until stream establishment.
pub static FILTER: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
/// Number of acknowledged queue entries discarded by the fixture.
pub static REMOVED: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
""")
    insert(lane, mark, """
        if FILTER.load(std::sync::atomic::Ordering::Relaxed) && !self.dark() {
            while let Some(pkt) = self.pending.as_ref().or_else(|| plane.out.front()) {
                let Some(rt) = plane.rt.as_ref() else { break; };
                let n = pkt.data.len();
                if n <= EPOCH_HDR_LEN + WIRE_CRC_LEN ||
                    !rt.sess.kcp().replay_confirmed(&pkt.data[EPOCH_HDR_LEN..n-WIRE_CRC_LEN]) {
                    break;
                }
                let old = self.take(plane).unwrap();
                plane.release(old.data);
                REMOVED.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            }
        }
        """ + mark)
    test = src / "olc/olc-client/src/vp8link.rs"
    start = 'let (mut client_stream, mut server_stream) = (up.unwrap(), down.unwrap());'
    insert(test, start, start + """
    let window: usize = mode.split('_').nth(1).unwrap().parse().unwrap();
    olc_vp8channel::lane::FILTER.store(mode.ends_with("_on"), std::sync::atomic::Ordering::Relaxed);
    b.link.transport.with_channel(|c| {
        assert!(c.data.rt.is_some());
        if window != 512 { c.data.set_window(window); }
        assert_eq!(c.data.rt.as_ref().unwrap().sess.kcp().snd_wnd() as usize, window);
    });
""")
    insert(test, 'if mode == "bulk" {', 'if mode.contains(\'_\') {')
    insert(test, "let chunks = self.payload.payload(", """
        let mode = std::env::var("OBHODUS_WORKLOAD").unwrap();
        let ms: u64 = mode.split_once('_').unwrap().0.parse().unwrap();
        let chunks = self.payload.payload(""")
    insert(test, "self.samples += 1;", """self.samples += 1;
        if mode.contains("_loss_") && self.samples % 101 == 0 { return; }""")
    insert(test, "&mut |f| handler(f));", """&mut |f| {
                    if ms == 0 { handler(f); return; }
                    let data = f.to_vec();
                    let next = handler.clone();
                    tokio::spawn(async move {
                        tokio::time::sleep(Duration::from_millis(ms)).await;
                        next(&data);
                    });
                });""")
    insert(test, 'println!("ENERGY_REPLAY mode={mode}', """
    let remote = b.link.transport.with_channel(|c| c.data.rt.as_ref().unwrap().sess.kcp().counters());
    let local = a.link.transport.with_channel(|c| c.data.rt.as_ref().unwrap().sess.kcp().counters());
    let rto = remote.lost_segs;
    let fast = remote.fast_retrans_segs;
    let early = remote.early_retrans_segs;
    let repeats = local.repeat_segs;
    use std::sync::atomic::Ordering::Relaxed;
    let q = olc_vp8channel::lane::MAX_Q.load(Relaxed);
    let removed = olc_vp8channel::lane::REMOVED.load(Relaxed);
    let age = olc_vp8channel::lane::MAX_NS.load(Relaxed) / 1000;
    println!("ENERGY_REPLAY mode={mode} removed={removed} remote_rto={rto} remote_fast={fast} remote_early={early} local_repeat={repeats} max_q={q} max_age_us={age}""")


def recheck(binary, destination):
    with destination.open("x", newline="") as out:
        writer = None
        for i in range(7):
            for delay in (0, 20, 50, 100):
                for link in ("clean", "loss"):
                    for trim in (("on", "off") if i % 2 else ("off", "on")):
                        row = dict(run=i, delay=delay, loss=link, trim=trim,
                                   **replay.run(binary, f"{delay}_512_{link}_{trim}"))
                        if row["useful"] != 24 * 1024 * 1024:
                            raise RuntimeError("Incomplete transfer")
                        if writer is None:
                            writer = csv.DictWriter(out, fieldnames=list(row))
                            writer.writeheader()
                        writer.writerow(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--target", type=Path)
    parser.add_argument("--pairs", action="store_true", help="Also run seven paired repetitions")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    binary = args.out / "host-queue"
    replay.build(args.core, binary, args.target or args.out / "target", instrument)
    with (args.out / "queue.csv").open("x", newline="") as output:
        writer = None
        for delay in (0, 20, 50, 100):
            cases = [(w, "clean", "off") for w in (512, 256, 172, 129, 86, 43)]
            cases += [(512, "clean", "on"), (512, "loss", "off"), (512, "loss", "on")]
            for window, link, trim in cases:
                row = dict(one_way_ms=delay, send_window=window, link=link, trim=trim,
                           **replay.run(binary, f"{delay}_{window}_{link}_{trim}"))
                if row["useful"] != 24 * 1024 * 1024:
                    raise RuntimeError("Incomplete transfer")
                if writer is None:
                    writer = csv.DictWriter(output, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                output.flush()
                print(row, flush=True)
    if args.pairs:
        recheck(binary, args.out / "queue_pairs.csv")


if __name__ == "__main__":
    main()
