#!/usr/bin/env python3
"""KTalk/Jitsi only: avoid copying a record immediately before authenticated open."""
from pathlib import Path
import subprocess
import sys
PATH = "olc/olc-jitsi/src/bridge.rs"

def apply(root):
    root=Path(root)
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()=="3c1e17bc4ce02035db23ed578fc81af73b8adbfb"
    p=root/PATH
    old=p.read_text()
    start=old.index("    pub async fn deliver_async(")
    end=old.index("\n    /// The decision of",start)
    block=old[start:end]
    assert block.count("if let Some(d) = delivery {") == 1
    assert block.count("if !d.data.is_empty() && f(d.data.clone(), queue).await {") == 1
    a=old.index("    fn commit(&self, gen: u64, d: Delivery)")
    b=old.index("\n    /// A Talk session",a)
    # commit only reads authenticated metadata: the data buffer is dead after
    # the receiver takes ownership. Never change authentication/sequence rules.
    assert "d.data" not in old[a:b]
    new=block.replace("if let Some(d) = delivery {","if let Some(mut d) = delivery {",1)
    new=new.replace("if !d.data.is_empty() && f(d.data.clone(), queue).await {",
                    "if !d.data.is_empty() && f(std::mem::take(&mut d.data), queue).await {",1)
    assert "d.data.clone()" not in new
    assert new.count("self.commit(gen, d)") == block.count("self.commit(gen, d)")
    updated=old[:start]+new+old[end:]
    p.write_text(updated)
    print("OBHODUS_KTALK_RECEIVE_EXTRA_RECORD_COPIES 1->0; AUTH_COMMIT_UNCHANGED")
if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    apply(Path(sys.argv[1]).resolve())
