"""Build only a private benchmark variant. Never edit the module cache."""
import hashlib
from pathlib import Path
import sys
src = Path(sys.argv[1])
assert src.as_posix() == 'vendor/gvisor.dev/gvisor/pkg/tcpip/adapters/gonet/gonet.go'
assert not src.is_symlink() and (Path('vendor').resolve() in src.resolve().parents)
assert hashlib.sha256(src.read_bytes()).hexdigest() == 'a87fb7e618ec493b090e789a0b254a800fd57050250902012684b5d9e58fcf58'
text = src.read_text()
def once(a, b):
    global text
    assert text.count(a) == 1
    text = text.replace(a, b)
once('if *timer != nil && !(*timer).Stop() {', '''previous := *cancelCh
	stopped := *timer != nil && (*timer).Stop()
	if *timer != nil && !stopped {''')
once('ch := *cancelCh\n\t*timer = time.AfterFunc', '''ch := *cancelCh
	// d.mu excludes other setters. Only a successful Stop proves this
	// timer's callback has not started. It must still own this channel.
	if stopped && ch == previous {
		(*timer).Reset(timeout)
		return
	}
	*timer = time.AfterFunc''')
src.write_text(text)
print('candidate',hashlib.sha256(src.read_bytes()).hexdigest())
