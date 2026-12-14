"""Host only. Observe the actual sender head (including pending) without removing anything."""
import csv
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pixel330"))
import replay


def insert(path, key, text):
    s = path.read_text()
    if s.count(key) != 1:
        raise ValueError(f"{path.name} anchor: {key}")
    path.write_text(s.replace(key, text))


def instrument(src):
    # replay.build calls this only in a disposable host test tree. Observe b
    # only, after the stream opens. The control direction has its own queue.
    vp = src / "olc/olc-vp8channel/src"
    kcp = src / "olc/olc-kcp/src/kcp.rs"
    with kcp.open("a") as out:
        out.write("""
impl Kcp {
    /// Paused-clock host replay only. Read-only classification of one full PUSH.
    pub fn watch_head(&self, bytes: &[u8]) -> Option<bool> {
        if bytes.len() < IKCP_OVERHEAD || bytes[4] != IKCP_CMD_PUSH { return None; }
        let word = |i| u32::from_le_bytes(bytes[i..i+4].try_into().unwrap());
        if word(0) != self.conv || word(20) as usize != bytes.len() - IKCP_OVERHEAD {
            return None;
        }
        Some(itimediff(word(12), self.snd_una) < 0)
    }
}
""")
    conn = vp / "conn.rs"
    insert(conn, "pub struct Plane {", """pub struct Plane {
    /// Host-only pre-dequeue observations for the selected sender.
    pub watch: Option<[u64; 8]>,""")
    insert(conn, "            out: VecDeque::new(),", """            watch: None,
            out: VecDeque::new(),""")
    mark = "let Some(frame) = self.take_fresh(plane, now) else {"
    insert(vp / "lane.rs", mark, """
        if let (Some(w), Some(rt), Some(head)) = (plane.watch.as_mut(), plane.rt.as_ref(),
            self.pending.as_ref().or_else(|| plane.out.front())) {
            let age_us = now.saturating_sub(head.queued).max(0) as u64 / 1000;
            let kcp = rt.sess.kcp();
            let late = age_us >= u64::from(kcp.rto()) * 1000;
            w[0] += 1;
            w[1] = w[1].max(plane.out.len() as u64 + u64::from(self.pending.is_some()));
            w[2] = w[2].max(age_us);
            w[3] += u64::from(late);
            w[4] += u64::from(self.pending.is_some());
            let n = head.data.len();
            if n > EPOCH_HDR_LEN + WIRE_CRC_LEN {
                if let Some(confirmed) = kcp.watch_head(&head.data[EPOCH_HDR_LEN..n-WIRE_CRC_LEN]) {
                    w[5] += 1;
                    w[6] += u64::from(confirmed);
                    w[7] += u64::from(confirmed && late);
                }
            }
        }
        """ + mark)
    f = src / "olc/olc-client/src/vp8link.rs"
    anchor = "let (mut client_stream, mut server_stream) = (up.unwrap(), down.unwrap());"
    insert(f, anchor, anchor + """
    b.link.transport.with_channel(|c| c.data.watch = Some([0; 8]));""")
    insert(f, 'if mode == "bulk" {', 'if mode.starts_with("watch_") {')
    insert(f, "    seq: u16,\n    payload: vp9::Payloader,", """    delay: u64,
    loss: bool,
    seq: u16,
    payload: vp9::Payloader,""")
    insert(f, "seq: 65500,", """seq: 65500,
            delay: std::env::var("OBHODUS_WORKLOAD").unwrap().split('_').nth(1).unwrap().parse().unwrap(),
            loss: std::env::var("OBHODUS_WORKLOAD").unwrap().ends_with("_loss"),""")
    insert(f, "self.samples += 1;", """self.samples += 1;
        if self.loss && self.samples % 101 == 0 { return; }
        let ms = self.delay;""")
    insert(f, "&mut |f| handler(f));", """&mut |f| {
                if ms == 0 { handler(f); return; }
                let data = f.to_vec();
                let next = handler.clone();
                tokio::spawn(async move {
                    tokio::time::sleep(Duration::from_millis(ms)).await;
                    next(&data);
                });
            });""")
    insert(f, 'println!("ENERGY_REPLAY mode={mode}', """
    let (watch, sent) = b.link.transport.with_channel(|c|
        (c.data.watch.unwrap(), c.data.rt.as_ref().unwrap().sess.kcp().counters()));
    let [heads, depth, age_us, late, pending, single, confirmed, both] = watch;
    let rto = sent.lost_segs;
    let repeat = a.link.transport.with_channel(|c| c.data.rt.as_ref().unwrap().sess.kcp().counters().repeat_segs);
    println!("ENERGY_REPLAY mode={mode} heads={heads} depth={depth} age_us={age_us} late={late} pending={pending} single={single} confirmed={confirmed} both={both} rto={rto} repeat={repeat}""")


def main(root):
    with tempfile.TemporaryDirectory() as work:
        binary = Path(work) / "watch"
        replay.build(root, binary, Path(work) / "target", instrument)
        os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
        writer = None
        for i in range(3):
            for d in (0, 20, 50, 100):
                for profile in ("clean", "loss"):
                    data = replay.run(binary, f"watch_{d}_{profile}")
                    assert data["useful"] == 24 * 1024 * 1024
                    assert 0 < data["single"] <= data["heads"]
                    assert data["both"] <= min(data["late"], data["confirmed"])
                    assert data["confirmed"] <= data["single"]
                    row = dict(run=i, delay=d, profile=profile, **data)
                    if writer is None:
                        writer = csv.DictWriter(sys.stdout, fieldnames=list(row), lineterminator="\n")
                        writer.writeheader()
                    writer.writerow(row)
                    sys.stdout.flush()


if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("assertions required")
    main(Path(sys.argv[1]).resolve())
