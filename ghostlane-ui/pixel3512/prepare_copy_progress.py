#!/usr/bin/env python3
"""Remove redundant per-write atomic progress counter from single-task SOCKS copy."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-client/src/copy.rs"
s = p.read_text()
edits = [
  [
    "use ghostlane_atomic64::AtomicU64;\n",
    ""
  ],
  [
    "/// [`copy_bidirectional`] with buffers from `pool`.\n",
    "// Both directions belong to the same future and are polled sequentially.\n// Use the existing successful-write counters rather than a second atomic.\nfn poll_next<L, R>(\n    l2r: &mut Direction<'_>,\n    r2l: &mut Direction<'_>,\n    left: &mut L,\n    right: &mut R,\n    cx: &mut Context<'_>,\n) -> Poll<Ended>\nwhere\n    L: AsyncRead + AsyncWrite + ReadReady + Unpin,\n    R: AsyncRead + AsyncWrite + ReadReady + Unpin,\n{\n    if !l2r.ended {\n        if let Poll::Ready(w) = l2r.poll(left, right, cx) {\n            l2r.ended = true;\n            return Poll::Ready(Ended::LeftToRight(w));\n        }\n    }\n    if !r2l.ended {\n        if let Poll::Ready(w) = r2l.poll(right, left, cx) {\n            r2l.ended = true;\n            return Poll::Ready(Ended::RightToLeft(w));\n        }\n    }\n    Poll::Pending\n}\n\nfn total_moved(l2r: &Direction<'_>, r2l: &Direction<'_>) -> u64 {\n    l2r.copied.wrapping_add(r2l.copied)\n}\n\n/// [`copy_bidirectional`] with buffers from `pool`.\n"
  ],
  [
    "    let moved = AtomicU64::new(0);\n    let mut l2r = Direction::new(pool, false);\n    let mut r2l = Direction::new(pool, right_eof_fails);\n    let mut counts = Counts::default();\n    let mut next = poll_fn(|cx| {\n        if !l2r.ended {\n            if let Poll::Ready(w) = l2r.poll(&mut left, &mut right, &moved, cx) {\n                l2r.ended = true;\n                return Poll::Ready(Ended::LeftToRight(w));\n            }\n        }\n        if !r2l.ended {\n            if let Poll::Ready(w) = r2l.poll(&mut right, &mut left, &moved, cx) {\n                r2l.ended = true;\n                return Poll::Ready(Ended::RightToLeft(w));\n            }\n        }\n        Poll::Pending\n    });",
    "    let mut l2r = Direction::new(pool, false);\n    let mut r2l = Direction::new(pool, right_eof_fails);\n    let mut counts = Counts::default();"
  ],
  [
    "        ended = &mut next => ended,",
    "        ended = poll_fn(|cx| poll_next(&mut l2r, &mut r2l, &mut left, &mut right, cx)) => ended,"
  ],
  [
    "    let mut seen = moved.load(Ordering::Relaxed);",
    "    let mut seen = total_moved(&l2r, &r2l);"
  ],
  [
    "            ended = &mut next => {",
    "            ended = poll_fn(|cx| poll_next(&mut l2r, &mut r2l, &mut left, &mut right, cx)) => {"
  ],
  [
    "                let now = moved.load(Ordering::Relaxed);",
    "                let now = total_moved(&l2r, &r2l);"
  ],
  [
    "        moved: &AtomicU64,\n        cx: &mut Context<'_>,\n    ) -> Poll<Way>\n    where\n        S: AsyncRead + ReadReady + Unpin,\n        D: AsyncWrite + Unpin,\n    {\n        let r = self.poll_inner(src, dst, moved, cx);",
    "        cx: &mut Context<'_>,\n    ) -> Poll<Way>\n    where\n        S: AsyncRead + ReadReady + Unpin,\n        D: AsyncWrite + Unpin,\n    {\n        let r = self.poll_inner(src, dst, cx);"
  ],
  [
    "    fn poll_inner<S, D>(\n        &mut self,\n        src: &mut S,\n        dst: &mut D,\n        moved: &AtomicU64,\n        cx: &mut Context<'_>,",
    "    fn poll_inner<S, D>(\n        &mut self,\n        src: &mut S,\n        dst: &mut D,\n        cx: &mut Context<'_>,"
  ],
  [
    "                            moved.fetch_add(n as u64, Ordering::Relaxed);\n",
    ""
  ],
  [
    "    #[tokio::test(start_paused = true)]\n    async fn a_silent_half_open_connection_ends_after_the_grace() {",
    "    #[test]\n    fn pixel3512_progress_sum_matches_wrapping_atomic_total() {\n        let pool = Pool::new();\n        let mut a = Direction::new(&pool, false);\n        let mut b = Direction::new(&pool, false);\n        let mut reference = 0u64;\n        for (way, n) in [(0, 1u64), (1, 16384), (0, u64::MAX - 1), (1, 9)] {\n            if way == 0 {\n                a.copied = a.copied.wrapping_add(n);\n            } else {\n                b.copied = b.copied.wrapping_add(n);\n            }\n            reference = reference.wrapping_add(n);\n            assert_eq!(total_moved(&a, &b), reference);\n        }\n    }\n\n    #[tokio::test(start_paused = true)]\n    async fn pixel3512_half_open_progress_preserves_grace_and_counts() {\n        let grace = Duration::from_secs(10);\n        let (local, mut app) = duplex(1024);\n        let (remote, mut server) = duplex(1024);\n        let stop = CancellationToken::new();\n        let task = tokio::spawn(async move {\n            copy_bidirectional(local, remote, false, grace, &stop).await\n        });\n        app.write_all(b\"request\").await.unwrap();\n        app.shutdown().await.unwrap();\n        let mut request = Vec::new();\n        server.read_to_end(&mut request).await.unwrap();\n        assert_eq!(request, b\"request\");\n        tokio::time::advance(Duration::from_secs(5)).await;\n        server.write_all(b\"reply\").await.unwrap();\n        let mut reply = [0; 5];\n        app.read_exact(&mut reply).await.unwrap();\n        assert_eq!(&reply, b\"reply\");\n        tokio::time::advance(Duration::from_secs(6)).await;\n        tokio::task::yield_now().await;\n        assert!(!task.is_finished(), \"progress must extend the half-open grace\");\n        server.shutdown().await.unwrap();\n        let (counts, end) = task.await.unwrap();\n        assert!(matches!(end, CopyEnd::Done), \"{end:?}\");\n        assert_eq!(counts.left_to_right, 7);\n        assert_eq!(counts.right_to_left, 5);\n    }\n\n    #[tokio::test(start_paused = true)]\n    async fn a_silent_half_open_connection_ends_after_the_grace() {"
  ]
]
for old, new in edits:
    if s.count(old) != 1:
        raise SystemExit("Unexpected SOCKS copy anchor: " + old[:100])
    s = s.replace(old, new, 1)
p.write_text(s)
