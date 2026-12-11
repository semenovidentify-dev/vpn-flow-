#!/usr/bin/env python3
"""Deterministic operation-count comparison of eager and lazy ICE-TCP deframers.
Model only: not Rust execution, a socket benchmark, or power measurement.
"""
import random

CAP = 8194
MAX = CAP - 2

def compare(wire, read_sizes, lazy):
    buf = bytearray(CAP)
    start = end = pos = calls = moved = reads = 0
    frames = []
    while pos < len(wire):
        have = end - start
        if lazy and start == end:
            start = end = 0
        elif start:
            if have < 2:
                missing = 2 - have
            else:
                size = int.from_bytes(buf[start:start + 2], "big")
                missing = max(0, 2 + min(size, MAX) - have)
            if not lazy or CAP - end < max(missing, 1):
                calls += 1
                moved += have
                buf[:have] = buf[start:end]
                start, end = 0, have
        n = min(read_sizes[reads % len(read_sizes)], len(wire) - pos, CAP - end)
        assert n > 0
        buf[end:end + n] = wire[pos:pos + n]
        reads += 1
        pos += n
        end += n
        while end - start >= 2:
            size = int.from_bytes(buf[start:start + 2], "big")
            if size > MAX:
                return frames, (calls, moved, reads), size
            if end - start < 2 + size:
                break
            start += 2
            if size:
                frames.append(bytes(buf[start:start + size]))
            start += size
    return frames, (calls, moved, reads), None

def main():
    rng = random.Random(3618)
    sizes = [0, 1, 7, 100, 1200, 1499, MAX]
    packets = [rng.randbytes(rng.choice(sizes)) for _ in range(1000)]
    wire = b"".join(len(p).to_bytes(2, "big") + p for p in packets)
    expected = [p for p in packets if p]
    plans = [[n] for n in (17, 127, 536, 1200, 1460, 4096, CAP)]
    plans.append([rng.randrange(1, CAP + 1) for _ in range(256)])
    print("read plan; eager copies/bytes/reads; lazy copies/bytes/reads")
    for plan in plans:
        a, old, err_a = compare(wire, plan, False)
        b, new, err_b = compare(wire, plan, True)
        assert a == b == expected and err_a is err_b is None
        print(plan[0] if len(plan) == 1 else "variable", old, new)
        # Oversized frame must fail at the same boundary, including when a
        # complete valid frame precedes the malformed frame.
        malformed = wire[:len(wire)] + (MAX + 1).to_bytes(2, "big")
        a, _, err_a = compare(malformed, plan, False)
        b, _, err_b = compare(malformed, plan, True)
        assert a == b == expected and err_a == err_b == MAX + 1
    # Tiny reads stress every header boundary without millions of iterations.
    short = [b"", b"x", b"xyz", b"", bytes(range(255)), b"a"]
    wire = b"".join(len(p).to_bytes(2, "big") + p for p in short)
    assert compare(wire, [1], True)[0] == compare(wire, [1], False)[0] == [p for p in short if p]
    print("OBHODUS_324_ICE_TCP_MODEL PASS")

if __name__ == "__main__":
    main()
