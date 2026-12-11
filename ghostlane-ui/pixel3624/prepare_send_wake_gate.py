#!/usr/bin/env python3
"""327: avoid waking blocked KCP senders on frames which cannot unblock them."""
import hashlib
from pathlib import Path
import sys
TARGET = "olc/olc-vp8channel/src/transport.rs"
BASE_SHA = "9d0db15470631d2044fd8bc13cd95310898aa73d1d56cac12b412b8526e93944"
EDITS = [
    ("let (verdict, reconnect, peer_arrived, data_readable, control_readable) =", "let (verdict, reconnect, peer_arrived, data_readable, control_readable, data_send_ready, control_send_ready) ="),
    ("                // has bytes to consume. Retain the existing send and\n                // lifecycle notifications and the timer fallback.", "                // has bytes to consume. A blocked sender similarly needs\n                // an open KCP window (or a closed plane). Preserve the\n                // existing timer and lifecycle notification fallbacks."),
    ("                (v, c.take_reconnect(), !was_seen && c.peer_seen(), data_readable, control_readable)", """                let data_send_ready = matches!(v, Inbound::Data)
                    && (c.data.rt.is_none() || c.data.writable());
                let control_send_ready = matches!(v, Inbound::Control)
                    && (c.control.rt.is_none() || c.control.writable());
                (v, c.take_reconnect(), !was_seen && c.peer_seen(),
                    data_readable, control_readable, data_send_ready, control_send_ready)"""),
    ("        if matches!(verdict, Inbound::Data) {\n            self.inner.data.notify_waiters();", "        if data_send_ready {\n            self.inner.data.notify_waiters();"),
    ("        if matches!(verdict, Inbound::Control) {\n            self.inner.control.notify_waiters();", "        if control_send_ready {\n            self.inner.control.notify_waiters();"),
]
ANCHOR = "    #[tokio::test(start_paused = true)]\n    async fn pixel3588_relaxed_vp9_resumes_on_work_and_unhealthy_link() {"
TEST = """    #[tokio::test(start_paused = true)]
    async fn pixel3624_blocked_senders_wake_only_when_window_opens_or_lifecycle_changes() {
        for carrier in [Carrier::Vp8, Carrier::Vp9] {
            let cfg = Config {
                channel_id: "send-wake".into(), room_url: "local".into(),
                options: Options::with_defaults(30, 64), constrained: true, carrier,
            };
            let (t, _events, task) = Transport::start_with(
                Channel::with_epoch(&cfg, now(), 7), &cfg, Arc::new(Sink::default()));
            t.confirm_peer(&format_peer_id(9)).unwrap();
            let (token, local_control) = t.with_channel(|ch| {
                ch.data.set_window(1);
                ch.control.set_window(1);
                (ch.token(), ch.control_epoch())
            });
            let data_hdr = epoch_header(token, 9, 7);
            let ctrl_hdr = epoch_header(token, 9 | crate::wire::CONTROL_EPOCH_FLAG, local_control);
            t.send(b"fill data window").await.unwrap();
            t.control_send(b"fill control window").await.unwrap();
            assert!(t.with_channel(|c| !c.data.writable() && !c.control.writable()));
            let dc = Arc::new(Counter::default());
            let cc = Arc::new(Counter::default());
            let dw = Waker::from(dc.clone());
            let cw = Waker::from(cc.clone());
            let mut data = pin!(t.send(b"second data"));
            let mut control = pin!(t.control_send(b"second control"));
            assert!(data.as_mut().poll(&mut Context::from_waker(&dw)).is_pending());
            assert!(control.as_mut().poll(&mut Context::from_waker(&cw)).is_pending());
            let mut wins = crate::segment::tests::seg(crate::segment::CMD_WINS, 0, 0);
            wins[6..8].copy_from_slice(&512u16.to_le_bytes());
            for _ in 0..100 {
                for (i, header) in [&data_hdr, &ctrl_hdr].into_iter().enumerate() {
                    let mut frame = Vec::new();
                    olc_kcp::link::wrap_into(&mut frame, header, &wins);
                    let verdict = t.handle_incoming_frame(&frame);
                    if i == 0 { assert!(matches!(verdict, Inbound::Data)); }
                    else { assert!(matches!(verdict, Inbound::Control)); }
                    *frame.last_mut().unwrap() ^= 1;
                    let _ = t.handle_incoming_frame(&frame);
                }
            }
            assert_eq!((dc.count(), cc.count()), (0, 0));
            assert!(data.as_mut().poll(&mut Context::from_waker(&dw)).is_pending());
            assert!(control.as_mut().poll(&mut Context::from_waker(&cw)).is_pending());
            // A real ACK/UNA frees the filled window without waiting for a tick.
            let mut ack = crate::segment::tests::seg(crate::segment::CMD_ACK, 0, 0);
            ack[6..8].copy_from_slice(&512u16.to_le_bytes());
            ack[16..20].copy_from_slice(&1u32.to_le_bytes());
            for header in [&data_hdr, &ctrl_hdr] {
                let mut frame = Vec::new();
                olc_kcp::link::wrap_into(&mut frame, header, &ack);
                let _ = t.handle_incoming_frame(&frame);
            }
            assert!(dc.count() > 0 && cc.count() > 0);
            assert!(matches!(data.as_mut().poll(&mut Context::from_waker(&dw)), Poll::Ready(Ok(()))));
            assert!(matches!(control.as_mut().poll(&mut Context::from_waker(&cw)), Poll::Ready(Ok(()))));
            // Window full again. Close must release both waiters.
            let mut data = pin!(t.send(b"third data"));
            let mut control = pin!(t.control_send(b"third control"));
            assert!(data.as_mut().poll(&mut Context::from_waker(&dw)).is_pending());
            assert!(control.as_mut().poll(&mut Context::from_waker(&cw)).is_pending());
            let counts = (dc.count(), cc.count());
            t.close();
            assert!(dc.count() > counts.0 && cc.count() > counts.1);
            assert!(matches!(data.as_mut().poll(&mut Context::from_waker(&dw)), Poll::Ready(Err(SendError::Closed))));
            assert!(matches!(control.as_mut().poll(&mut Context::from_waker(&cw)), Poll::Ready(Err(SendError::Closed))));
            task.await.unwrap();
        }
    }

"""
def apply(root):
    p = Path(root) / TARGET
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == BASE_SHA, "not exact shipped effective transport.rs"
    s = raw.decode()
    for old,new in EDITS:
        assert s.count(old) == 1, old[:80]
        s = s.replace(old,new,1)
    assert s.count(ANCHOR) == 1
    p.write_text(s.replace(ANCHOR, TEST + ANCHOR, 1))
    print("OBHODUS_3624_EXACT_BASE_SOURCE PASS")
if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.flags.optimize:
        raise SystemExit("use exact effective tree, assertions required")
    apply(sys.argv[1])
