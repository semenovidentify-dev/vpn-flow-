#!/usr/bin/env python3
"""Narrow 349 receive bounds, based on ghostlane-project/xray-rust
fcfe7596 and a45f1592. Apply only after the complete 348 native overlays.
Preserves public Inbound variants and 331/332 metrics, wake and wire paths.
"""
from pathlib import Path
import hashlib
import sys

HERE = Path(__file__).resolve().parent
FILES = ("prepare_bounds.py", "kcp_bounds_tests.rs", "vp8_bounds_tests.rs")
KCP = "olc/olc-kcp/src/"
VP = "olc/olc-vp8channel/src/"
CLIENT = "olc/olc-client/src/"
def manifest():
    return hashlib.sha256("".join(
        f"{name}\0{hashlib.sha256((HERE/name).read_bytes()).hexdigest()}\n"
        for name in FILES
    ).encode()).hexdigest()

def one(s,a,b):
    assert s.count(a) == 1, (a[:160], s.count(a))
    return s.replace(a,b,1)

def fixtures(root):
    p = root/(KCP+"tests.rs")
    s=p.read_text()
    fixture=(HERE/"kcp_bounds_tests.rs").read_text()
    if "fn pixel349_future_una_drops_nothing" not in s:
        p.write_text(s+"\n"+fixture)
    else:
        assert fixture in s
    p=root/"olc/olc-vp8channel/tests/pixel349_bounds.rs"
    fixture=(HERE/"vp8_bounds_tests.rs").read_text()
    if p.exists(): assert p.read_text()==fixture
    else: p.write_text(fixture)

def apply(root):
    pending={}
    def edit(path,old,new):
        p=root/path
        pending[p]=one(pending.get(p,p.read_text()),old,new)

    # Reject acknowledgements beyond the sender's next sequence, preserving
    # modular KCP arithmetic, all ACK/flush profiling and retransmit policy.
    edit(KCP+"kcp.rs", "if self.parse_una(una) > 0 {",
        "if itimediff(una, self.snd_nxt) <= 0 && self.parse_una(una) > 0 {")

    # General KCP Reader defaults to its existing 8 MiB, scoped room read
    # plane bound below. Preserve 330's append/partial-segment fast paths.
    edit(KCP+"message.rs", "#[derive(Debug, Default)]\npub struct Reader {\n",
        "#[derive(Debug)]\npub struct Reader {\n    limit: usize,\n")
    edit(KCP+"message.rs", "impl Reader {\n    /// A reader at a message boundary.\n",
        """impl Default for Reader {
    fn default() -> Self {
        Self::with_limit(MAX_MESSAGE)
    }
}

impl Reader {
    /// A reader at a message boundary.
""")
    edit(KCP+"message.rs", "    /// The next whole message,",
        """    /// A scoped receive cap, never larger than the general KCP cap.
    #[must_use]
    pub fn with_limit(limit: usize) -> Self {
        Self {
            limit: limit.min(MAX_MESSAGE),
            hdr: [0; LEN_PREFIX],
            hdr_have: 0,
            need: 0,
            body: Vec::new(),
            dead: false,
        }
    }

    /// The next whole message,""")
    edit(KCP+"message.rs","if size as usize > MAX_MESSAGE {","if size as usize > self.limit {")

    edit(VP+"conn.rs","/// Why a message was not taken.",
        """/// Largest received KCP message for a room's planes. A legitimate
/// peer's record is <= 32,820 bytes and the transport cap is 61,440;
/// twice that cap plus headroom. The prefix is not authenticated.
pub const MAX_INBOUND_MESSAGE: usize = 128 * 1024;

/// Why a message was not taken.""")
    edit(VP+"conn.rs","    read_dead: bool,\n","    read_dead: bool,\n    end_unreported: bool,\n")
    edit(VP+"conn.rs","            reader: message::Reader::new(),\n            read_dead: false,",
        "            reader: message::Reader::with_limit(MAX_INBOUND_MESSAGE),\n            read_dead: false,\n            end_unreported: false,")
    edit(VP+"conn.rs","                rt.read_dead = true;\n                None",
        "                rt.read_dead = true;\n                rt.end_unreported = true;\n                None")
    edit(VP+"conn.rs","    /// `probe`: the newest push held back,",
        """    /// Whether a receive length past the cap ended this plane, once.
    pub fn take_ended(&mut self) -> bool {
        self.rt.as_mut().is_some_and(|rt| std::mem::take(&mut rt.end_unreported))
    }

    /// `probe`: the newest push held back,""")
    for lane in ("data","control"):
        edit(VP+"channel.rs",f"        self.{lane}.read()\n",
            f"""        let msg = self.{lane}.read();
        if msg.is_none() && self.{lane}.take_ended() {{
            self.reconnect_wanted = Some("oversize message on the {lane} plane");
        }}
        msg
""")

    # Filter a wrong confirmed source before the peer-seen latch can move.
    # Same existing classification as a control message not addressed here:
    # 331's carrier-health meter deliberately has a fixed exhaustive bucket set.
    edit(VP+"channel.rs","        self.peer_seen = true;",
        """        if self.peer_confirmed
            && h.src & CONTROL_EPOCH_FLAG != 0
            && !payload.is_empty()
            && h.dst == self.control_epoch()
            && h.src != (self.peer_epoch | CONTROL_EPOCH_FLAG)
        {
            return Inbound::ControlNotOurs;
        }
        self.peer_seen = true;""")
    # Take the one-shot notification while locked, call the provider after
    # unlocking. Do not alter separate data/control read wake admissions.
    edit(VP+"transport.rs", """            {
                let mut c = self.core();
                if let Some(m) = f(&mut c) {
                    return Some(m);
                }
                if c.is_closed() {
                    return None;
                }
            }
            n.await;""",
        """            let (got, reconnect, closed) = {
                let mut c = self.core();
                let got = f(&mut c);
                (got, c.take_reconnect(), c.is_closed())
            };
            if let Some(reason) = reconnect {
                self.inner.stream.reconnect(reason);
            }
            if let Some(m) = got {
                return Some(m);
            }
            if closed {
                return None;
            }
            n.await;""")

    # Drop oversized frames before lock/parse; the existing BadHeader metric
    # is intentionally reused instead of widening the Inbound enum.
    # Channel may be called directly by fixtures; guard its parse as well.
    edit(VP+"transport.rs", "    pub fn handle_incoming_frame(&self, frame: &[u8]) -> Inbound {\n",
        """    pub fn handle_incoming_frame(&self, frame: &[u8]) -> Inbound {
        if frame.len() > crate::wire::MAX_INBOUND_FRAME {
            return Inbound::BadHeader;
        }
""")
    # 331 wraps the at-track parser in measurement; use its exact parsing
    # anchor, keeping all legitimate observations and idle counters.
    edit(VP+"channel.rs","        let Some(h) = parse_epoch_header(frame) else {",
        """        if frame.len() > crate::wire::MAX_INBOUND_FRAME {
            return Inbound::BadHeader;
        }
        let Some(h) = parse_epoch_header(frame) else {""")
    edit(VP+"wire.rs","/// A datagram too large for one sample (`ErrTrafficPayloadTooLarge`).",
        """/// A received frame can be twice the legitimate maximum sample.
pub const MAX_INBOUND_FRAME: usize = 2 * MAX_PAYLOAD_SIZE;
/// A receive batch delivers at most 256 records; usual writer limit is 64.
pub const MAX_DATAGRAMS_PER_FRAME: usize = 256;

/// Retain a bounded prefix while validating the whole batch. A malformed
/// tail still rejects the entire batch, preserving the original parser.
#[must_use]
pub fn split_datagram_batch_bounded(payload: &[u8]) -> Option<Vec<&[u8]>> {
    let mut rest = payload.strip_prefix(&DATAGRAM_BATCH_MAGIC)?;
    let mut packets = Vec::new();
    while !rest.is_empty() {
        if rest.len() < BATCH_LEN_LEN {
            return None;
        }
        let size = usize::from(u16::from_be_bytes([rest[0], rest[1]]));
        rest = &rest[BATCH_LEN_LEN..];
        if size == 0 || rest.len() < size {
            return None;
        }
        if packets.len() < MAX_DATAGRAMS_PER_FRAME {
            packets.push(&rest[..size]);
        }
        rest = &rest[size..];
    }
    Some(packets)
}

/// A datagram too large for one sample (`ErrTrafficPayloadTooLarge`).""")
    edit(VP+"channel.rs","split_datagram_batch_payload, split_datagram_payload",
        "split_datagram_batch_bounded, split_datagram_payload")
    edit(VP+"channel.rs","split_datagram_batch_payload(payload)",
        "split_datagram_batch_bounded(payload)")

    # Preserve the existing callback, ownership and crypto. Reject an
    # impossible sealed-record length before its sink lock and Vec copy.
    edit(CLIENT+"vp8link.rs",
        """        let dsinks = sinks.clone();
        let on_datagram: olc_vp8channel::channel::DatagramSink = Box::new(move |d: &[u8]| {
            let sink = locked(&dsinks).datagram.clone();
            if let Some(sink) = sink {
                let mut owned = d.to_vec();
                sink(&mut owned);
            }
        });""",
        "        let on_datagram = datagram_handler(sinks.clone());")
    edit(CLIENT+"vp8link.rs","impl Vp8Link {\n",
        """// A sealed datagram shorter than its fixed overhead cannot be genuine.
fn datagram_handler(sinks: Arc<Mutex<Sinks>>) -> olc_vp8channel::channel::DatagramSink {
    Box::new(move |d: &[u8]| {
        if d.len() < olc_wire::record::WIRE_OVERHEAD {
            return;
        }
        let sink = locked(&sinks).datagram.clone();
        if let Some(sink) = sink {
            let mut owned = d.to_vec();
            sink(&mut owned);
        }
    })
}

impl Vp8Link {
""")
    edit(CLIENT+"vp8link.rs","    /// What the fake engine says its readers hold.",
        """    #[test]
    fn pixel349_short_record_goes_no_further() {
        let seen = Arc::new(Mutex::new(Vec::new()));
        let log = seen.clone();
        let sinks = Arc::new(Mutex::new(Sinks::default()));
        locked(&sinks).datagram = Some(Arc::new(move |d: &mut [u8]| {
            locked(&log).push(d.len());
        }));
        let mut handler = datagram_handler(sinks);
        let min = olc_wire::record::WIRE_OVERHEAD;
        for len in [0, 1, min - 1, min, min + 1, 1500] {
            handler(&vec![0u8; len]);
        }
        assert_eq!(*locked(&seen), [min, min + 1, 1500]);
    }

    /// What the fake engine says its readers hold.""")
    assert len(pending)==7, list(pending)
    for p,s in pending.items():
        p.write_text(s)
        print("OBHODUS_349_BOUNDS_SCOPE",p.relative_to(root))
    fixtures(root)

if __name__=="__main__":
    assert not sys.flags.optimize
    if sys.argv[1]=="--manifest":
        assert len(sys.argv)==2
    elif sys.argv[1]=="--fixtures-only":
        assert len(sys.argv)==3
        fixtures(Path(sys.argv[2]).resolve())
    else:
        assert len(sys.argv)==2
        apply(Path(sys.argv[1]).resolve())
    print("OBHODUS_349_BOUNDS_MANIFEST", manifest())
