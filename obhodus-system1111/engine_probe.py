"""Run the pinned upstream interop gate. Its RSS sample sees the Python shim.
Measure the Rust child separately on Linux and log aggregate numbers only.
No Android profile, traffic capture, session identifiers or raw room logs.
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import time

carrier, variant, seq = sys.argv[1:]
assert carrier in ("mtslink", "ktalk") and variant in ("before", "after") and seq in ("1","2")
d = Path(os.environ["RUNNER_TEMP"]) / "engines"
binary = (d / variant / "ghostlane-engine").resolve()
shim = d / variant / "interop"
assert binary.is_file() and shim.is_file()
out = d / f"{carrier}-{variant}-{seq}.log"
series = {}
hz = os.sysconf('SC_CLK_TCK')
print("ENGINE_AB", carrier, variant, seq, flush=True)
with out.open("wb") as fd:
    job = subprocess.Popen(["bash", f"olc/interop/{carrier}.sh", str(shim), "gate"], stdout=fd, stderr=fd)
    while job.poll() is None:
        for directory in Path('/proc').glob('[0-9]*'):
            try:
                if os.readlink(directory / "exe") != str(binary):
                    continue
                stat = (directory / "stat").read_text().rsplit(")", 1)[1].split()
                cpu_ms = (int(stat[11]) + int(stat[12])) * 1000 / hz
                snap = (directory / "status").read_text()
                m = {k:int(v) for k,v in re.findall(r'^(VmRSS|VmHWM|RssAnon|RssFile|Threads):\s+(\d+)',snap,re.M)}
                if "VmRSS" in m:
                    series.setdefault((directory.name,stat[19]),[]).append((time.monotonic(), cpu_ms, m))
            except (OSError,ValueError,IndexError):
                continue
        time.sleep(0.25)

rows = [row for task in series.values() for row in task]
def peak(field):
    return max((m.get(field,0) for _,_,m in rows),default=0)

quiet = []
for track in series.values():
    index = 0
    for t, cpu, _ in track:
        while index+1<len(track) and t - track[index+1][0] >= 30:
            index += 1
        if t - track[index][0] >= 30:
            quiet.append((cpu-track[index][1])*30/(t-track[index][0]))
print("RUST_CHILD", carrier, variant, seq, "samples",len(rows),"processes",len(series),
      "peak_RSS_KiB",peak("VmRSS"),"HWM_KiB",peak("VmHWM"),"peak_anon_KiB",peak("RssAnon"),
      "peak_file_KiB",peak("RssFile"),"lowest_30s_CPU_ms",round(min(quiet),1) if quiet else "unavailable")
cells = {}
for line in out.read_text(errors="replace").splitlines():
    match = re.search(r'cell [a-z0-9_/-]+/(S\d+): (\w+) map\[([a-z0-9_:.e+ -]*)\]', line)
    if match:
        cells[match[1]] = match[2]
        print("SAMPLE",carrier,variant,seq,*match.groups())
    elif "cell failed:" in line and "rss grew by" in line:
        print("RSS_LIMIT",re.findall(r"\b\d+\b",line)[1:4])
    elif re.search(r"--- (?:PASS|FAIL): TestGateRust\w+ \([0-9.]+s\)",line):
        print(line.strip())
    elif job.returncode and re.search(r'build failed|could not compile|failed to run|^panic: |not found|unexpected exit',line,re.I):
        print("probe reason",re.sub(r'[^a-zA-Z ]','',line.split(':',1)[0])[:80])
assert job.returncode==0, "Pinned Go interop failed"
assert rows, "Rust worker not observed"
assert cells == {"S"+str(i):"pass" for i in range(8 if carrier=="ktalk" else 6)}, cells
