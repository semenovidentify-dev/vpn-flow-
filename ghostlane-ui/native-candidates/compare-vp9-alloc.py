#!/usr/bin/env python3
"""Compare host allocator calls. Requested bytes include realloc sizes, not peak RAM."""
import re
import sys
from pathlib import Path
PAT = re.compile(r"ALLOC size=(\d+) iterations=(\d+) fragments=(\d+) alloc=(\d+) realloc=(\d+) requested=(\d+)")
def read(path):
    rows = {}
    for m in PAT.finditer(Path(path).read_text()):
        size, *values = map(int, m.groups())
        if size in rows:
            raise ValueError(f"duplicate size {size}")
        rows[size] = values
    if set(rows) != {80, 1400, 4096, 16384, 61440}:
        raise ValueError("incomplete measurements")
    return rows
old, new = map(read, sys.argv[1:])
print("bytes | fragments/run | V33 calls/run | lab calls/run | V33 requested/run | lab requested/run")
for size, (n, f, a, r, b) in sorted(old.items()):
    nn, ff, aa, rr, bb = new[size]
    assert (n, f) == (nn, ff)
    assert aa + rr <= a + r, f"allocation regression at {size}"
    print(f"{size} | {f/n:g} | {(a+r)/n:g} | {(aa+rr)/n:g} | {b/n:g} | {bb/n:g}")
print("Host allocation comparison passed; no inference about device power.")
