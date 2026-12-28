from pathlib import Path
from statistics import median
import sys

data = {}
for line in Path(sys.argv[1]).read_text().splitlines():
    cols = line.split()
    if line.startswith("BLOCK "):
        _, block, variant = cols
    if line.startswith("BenchmarkBoundary"):
        assert int(cols[1]) == 24000
        row = data.setdefault(int(block), {})
        assert variant not in row
        row[variant] = {u: float(v) for v, u in zip(cols[2::2], cols[3::2])}
assert sorted(data) == list(range(1, 9))
for a, b in [("original", "timer"), ("original", "buffers"), ("original", "both"),
             ("timer", "both"), ("buffers", "both")]:
    print(a, "->", b)
    for unit in ["ns/op", "cpu-ns/op", "B/op", "allocs/op"]:
        aa = [row[a][unit] for row in data.values()]
        bb = [row[b][unit] for row in data.values()]
        pct = [(y/x-1)*100 for x,y in zip(aa,bb)]
        print(f"{unit}: {median(aa):.2f} -> {median(bb):.2f} paired {median(pct):+.2f}%  "
              f"range [{min(pct):+.2f},{max(pct):+.2f}] lower {sum(x<0 for x in pct)}/8")
