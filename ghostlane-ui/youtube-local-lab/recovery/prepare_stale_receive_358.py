#!/usr/bin/env python3
"""Independent regression for stale receive generation on effective Jitsi bridge.
Do not use the test patch for a release binary until full suite is reviewed.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'olc/olc-jitsi/src/bridge.rs'
s=p.read_text()
mode=sys.argv[2]
if mode=='test':
    a='    /// Window frames never reach the data callback; a mark is echoed to its'
    assert s.count(a)==1
    test='''    #[tokio::test(start_paused = true)]
    async fn obhodus_audit_retired_receive_never_reaches_data_or_window() {
        let opens=Arc::new(AtomicBool::new(true));
        let r=rig_gated(FrameMode::Plain,true,&opens);
        let old=r.bridge.mark_ready();
        r.bridge.confirm_peer("0000b0b0").unwrap();
        let local=r.bridge.local_epoch();
        let fresh=r.bridge.mark_ready();
        // An event already queued on a retired bridge must never be delivered
        // even if its frame has otherwise valid epochs/current authenticated peer.
        r.bridge.deliver_async(old,Some(&from_peer(0xb0b0,local,b"stale","ep-b"))).await;
        assert!(r.data.lock().unwrap().is_empty(),"retired receive reached callback");
        r.bridge.deliver_async(fresh,Some(&from_peer(0xb0b0,local,b"fresh","ep-b"))).await;
        assert_eq!(r.data.lock().unwrap().as_slice(),[b"fresh".to_vec()]);
        let mark=WindowFrame{kind:WindowKind::Mark,sender_epoch:0xb0b0,receiver_epoch:local,counter:4242};
        r.bridge.deliver_async(old,Some(&window_from(&mark,"ep-b"))).await;
        assert!(r.wire.marks().is_empty(),"retired receive emitted relay echo");
        r.bridge.deliver_async(fresh,Some(&window_from(&mark,"ep-b"))).await;
        assert_eq!(r.wire.marks().len(),1);
    }

    #[tokio::test(start_paused = true)]
    async fn obhodus_audit_retired_receive_during_reconnect_is_inert() {
        let opens=Arc::new(AtomicBool::new(true));
        let r=rig_gated(FrameMode::Plain,false,&opens);
        let old=r.bridge.mark_ready();
        r.bridge.reset_for_reconnect();
        // Receiver 0 is admissible in plain Jitsi before a peer is learned.
        // Old queued events must still be rejected before the new bridge opens.
        r.bridge.deliver_async(old,Some(&from_peer(0xb0b0,0,b"stale","ep-b"))).await;
        assert!(r.data.lock().unwrap().is_empty(),"retired receive reached callback during reconnect");
        assert_eq!(r.bridge.peer_epoch(),0);
        r.bridge.set_wire(Some(r.wire.clone()));
        let fresh=r.bridge.mark_ready();
        r.bridge.deliver_async(fresh,Some(&from_peer(0xb0b0,0,b"fresh","ep-b"))).await;
        assert_eq!(r.data.lock().unwrap().as_slice(),[b"fresh".to_vec()]);
    }

'''
    s=s.replace(a,test+a,1)
elif mode=='candidate':
    a='    fn process(&self, gen: u64, msg: Option<&Message>) -> (bool, Option<Delivery>) {\n'
    assert s.count(a)==1
    assert 'obhodus_audit_retired_receive_never_reaches_data_or_window' in s
    s=s.replace(a,a+'''        // A retired receive loop cannot touch the new bridge or its callbacks.
        if self.generation() != gen || self.is_closed() {
            return (false, None);
        }
''',1)
    a='    pub fn reset_for_reconnect(&self) {\n        self.set_not_ready();\n'
    assert s.count(a)==1
    s=s.replace(a,a+'        // Fence the retiring receive loop before resetting epochs/windows.\n        self.sh.generation.fetch_add(1, Ordering::AcqRel);\n',1)
    a='        let reset = {\n            let mut c = lock(&self.sh.core);\n'
    assert s.count(a)==1
    s=s.replace(a,a+'            if self.generation() != gen || self.is_closed() { return; }\n',1)
    a='                self.window_frame(&m.from, &f);'
    assert s.count(a)==1
    s=s.replace(a,'                self.window_frame(gen, &m.from, &f);',1)
    a='    fn window_frame(&self, from: &str, f: &WindowFrame) {\n        let (action, wire, local) = {\n            let mut c = lock(&self.sh.core);\n'
    assert s.count(a)==1
    s=s.replace(a,'    fn window_frame(&self, gen: u64, from: &str, f: &WindowFrame) {\n        let (action, wire, local) = {\n            let mut c = lock(&self.sh.core);\n            if self.generation() != gen || self.is_closed() { return; }\n',1)
    a='    fn process_seq(&self, gen: u64, from: &str, raw: &[u8]) -> (bool, Option<Delivery>) {\n        let rx = {\n            let mut c = lock(&self.sh.core);\n'
    assert s.count(a)==1
    s=s.replace(a,a+'            if self.generation() != gen || self.is_closed() { return (false, None); }\n',1)
else:
    raise ValueError(mode)
p.write_text(s)
