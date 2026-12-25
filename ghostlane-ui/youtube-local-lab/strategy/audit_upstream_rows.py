#!/usr/bin/env python3
"""Independent, read-only compatibility report. Does not output raw upstream strategies."""
import csv
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

EXPECTED = "5863122486bcf938c51dfb15e52afd13386076b9"
AUDIT = re.compile(r"-([srd])([1-9]|[1-5][0-9]|6[0-4])(?:\+s([mse])?)?")
FLAGS = {
    "a": "UDP fake count (UDP blocked in stage1)",
    "A": "adaptive group/fallback condition (no autonomous strategy switching)",
    "f": "fake TCP transmission (not reviewed)",
    "Q": "fake TLS modification (not reviewed)",
    "d": "TCP disorder (not implemented in stage1)",
    "o": "TCP out-of-band (not reviewed)",
    "q": "disorder/out-of-band (not reviewed)",
    "r": "TLS record modification (not implemented in stage1)",
    "M": "HTTP modification (TLS-only stage1)",
    "n": "fake SNI value (destination/placeholder prohibited)",
    "t": "TTL manipulation (not reviewed)",
    "S": "TCP MD5 signature option (not reviewed)",
    "m": "TLS minor-version modification (not reviewed)",
    "e": "out-of-band data value (not reviewed)",
    "O": "fake offset (not reviewed)",
}
def audit(tokens, disorder=False):
    if not 1 <= len(tokens) <= 12 or tokens.count("-a1") > 1:
        return False
    steps = 0
    for token in tokens:
        if token == "-a1":
            continue
        match = AUDIT.fullmatch(token)
        if not match or (match.group(1) == "d" and not disorder):
            return False
        steps += 1
    return 1 <= steps <= 11

def row_reasons(tokens):
    counts = Counter()
    split_count = 0
    for token in tokens:
        if token.startswith("-s"):
            split_count += 1
            if token != "-s1":
                counts["split offset/anchor differs from fixed absolute 1"] += 1
        elif token.startswith("-") and len(token) >= 2:
            counts[FLAGS.get(token[1], "unknown option")] += 1
        else:
            counts["non-option value or SNI placeholder"] += 1
        if token.startswith(("-s", "-d", "-r", "-o", "-q", "-f", "-O")):
            if ":" in token:
                counts["repeat/spacing offset grammar not supported"] += 1
            if "+" in token:
                counts["relative offset/anchor not supported by stage1"] += 1
            if re.match(r"-[sdrqfoO]-",token):
                counts["negative offset not reviewed"] += 1
    if split_count != 1:
        counts["stage1 requires exactly one split operation"] += 1
    if len(tokens) != 1:
        counts["stage1 accepts only one complete allowlisted token"] += 1
    return " | ".join(f"{reason} [{count}]" for reason, count in sorted(counts.items()))

def main():
    raw = Path(sys.argv[1]).read_bytes()
    actual = hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
    if actual != EXPECTED:
        raise SystemExit("Unexpected upstream blob; not the audited stable release")
    rows = raw.decode("ascii").splitlines()
    assert len(rows) == 60
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["line","stage1_compatible","future_split_record_syntax_only",
                     "future_split_record_disorder_syntax_only","stage1_rejection_reasons"])
    for line, row in enumerate(rows,1):
        tokens = row.split(" ")
        compatible = tokens == ["-s1"]
        writer.writerow([line, str(compatible).lower(), str(audit(tokens)).lower(),
                         str(audit(tokens, True)).lower(), "" if compatible else row_reasons(tokens)])
if __name__ == "__main__":
    main()
