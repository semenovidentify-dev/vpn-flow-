# Scan hash metadata audit

Base: 45f5f8ed8b27097fb13e05e9029f43d0504c3c3a, file_scan.go.

scanHash checks descriptor identity/size/mtime before reading and path identity/size/mtime after reading, but not descriptor ctime after reading. A same-size rewrite with restored mtime can pass these predicates. Linux experiment below executed successfully: legacy metadata matches=True, ctime changed=True, mixed digest differs from both versions=True. This is a deterministic reproduction of the predicate weakness, not an execution of Go scanHash or a macOS test.

```python
import tempfile, os, hashlib
with tempfile.TemporaryDirectory() as d:
    p=d+'/a'
    with open(p,'wb') as w: w.write(b'A'*131072)
    s=os.stat(p)
    with open(p,'rb',buffering=0) as f:
        a=f.read(65536)
        with open(p,'r+b',buffering=0) as w: w.write(b'B'*131072)
        os.utime(p,ns=(s.st_atime_ns,s.st_mtime_ns))
        b=f.read()
        t=os.fstat(f.fileno())
        assert (s.st_ino,s.st_dev,s.st_size,s.st_mtime_ns)==(t.st_ino,t.st_dev,t.st_size,t.st_mtime_ns)
        assert s.st_ctime_ns!=t.st_ctime_ns
        assert hashlib.sha256(a+b).digest() not in [hashlib.sha256(x*131072).digest() for x in (b'A',b'B')]
```

Next: platform-specific ctime snapshot (Darwin/Linux), compare original, pre/post descriptor and final path metadata, reject changed snapshots; deterministic Go regression via injected reader or read hook, no production global mutable hook. Limit each read to remaining budget, accounting for EOF probe explicitly: current loop may read up to 64KiB beyond expected size on growth. Preserve partial report and read-only behavior. Metadata checks are not atomic snapshots and cannot eliminate all races. No product changes, compilation, deployment or private data in this audit.
