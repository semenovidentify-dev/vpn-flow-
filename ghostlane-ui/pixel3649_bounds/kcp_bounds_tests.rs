
/// A packet of one header-only segment of command `cmd` that acknowledges up
/// to `una`.
fn pixel349_header_only(cmd: u8, una: u32) -> Vec<u8> {
    let mut p = vec![0u8; IKCP_OVERHEAD];
    p[0..4].copy_from_slice(&1u32.to_le_bytes());
    p[4] = cmd;
    p[6..8].copy_from_slice(&32u16.to_le_bytes());
    p[16..20].copy_from_slice(&una.to_le_bytes());
    p
}

#[test]
fn pixel349_future_una_drops_nothing() {
    let mut k = Kcp::new(1);
    k.set_stream(true);
    k.wnd_size(32, 32);
    k.nodelay(1, 10, 2, 1);
    k.send(&[7; 3000]);
    let mut out = Vec::new();
    k.flush(FlushType::Full, 0, &mut |p: &[u8]| out.push(p.to_vec()));
    assert_eq!(k.wait_snd(), 3, "three segments sent, none acknowledged");
    // The header names no segment of ours: nothing was sent that far.
    k.input(&pixel349_header_only(IKCP_CMD_WINS, 5000), true, false, 10, &mut |_| {});
    assert_eq!(k.wait_snd(), 3, "a forged una dropped what is still owed");
    // Up to what was sent is the peer's to say.
    k.input(&pixel349_header_only(IKCP_CMD_WINS, 2), true, false, 10, &mut |_| {});
    assert_eq!(k.wait_snd(), 1);
    k.input(&pixel349_header_only(IKCP_CMD_WINS, 3), true, false, 10, &mut |_| {});
    assert_eq!(k.wait_snd(), 0, "una equal to the next number acknowledges all");
}


#[test]
fn pixel349_future_una_wraps_correctly() {
    let mut k = Kcp::new(1);
    k.set_stream(true);
    k.wnd_size(32, 32);
    k.nodelay(1, 10, 2, 1);
    k.snd_una = u32::MAX - 1;
    k.snd_nxt = u32::MAX - 1;
    k.send(&[7; 3000]);
    k.flush(FlushType::Full, 0, &mut |_| {});
    assert_eq!(k.wait_snd(), 3);
    assert_eq!(k.snd_nxt, 1);
    k.input(&pixel349_header_only(IKCP_CMD_WINS, 4), true, false, 10, &mut |_| {});
    assert_eq!(k.wait_snd(), 3, "future UNA after wrap acknowledges nothing");
    k.input(&pixel349_header_only(IKCP_CMD_WINS, 0), true, false, 10, &mut |_| {});
    assert_eq!(k.wait_snd(), 1);
    k.input(&pixel349_header_only(IKCP_CMD_WINS, 1), true, false, 10, &mut |_| {});
    assert_eq!(k.wait_snd(), 0);
}
