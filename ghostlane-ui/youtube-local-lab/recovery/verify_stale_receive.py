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
else:
    raise ValueError(mode)
p.write_text(s)
