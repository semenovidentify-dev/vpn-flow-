"""Pair within a single run, never compare unrelated CI hosts."""
from pathlib import Path
from statistics import median
import re,sys
data={}
for line in Path(sys.argv[1]).read_text().splitlines():
    cols=line.split()
    if line.startswith("PAIR "):
        _,pair,variant=cols
    if line.startswith("Benchmark"):
        name=re.sub(r'-\d+$','',cols[0])
        vals={unit:float(x) for x,unit in zip(cols[2::2],cols[3::2])}
        data.setdefault(name,{}).setdefault(int(pair),{})[variant]=vals
assert len(data)==4
for name,rows in data.items():
    assert len(rows)==10
    print(name)
    for unit in ["ns/op","cpu-ns/op","B/op","allocs/op"]:
        a=[x["original"][unit] for x in rows.values()]
        b=[x["reuse"][unit] for x in rows.values()]
        assert all(i>0 for i in a)
        diff=[(j/i-1)*100 for i,j in zip(a,b)]
        print(f"{unit}: {median(a):.2f} -> {median(b):.2f}   paired {median(diff):+.2f}%  range [{min(diff):+.2f},{max(diff):+.2f}] lower {sum(x<0 for x in diff)}/10")
