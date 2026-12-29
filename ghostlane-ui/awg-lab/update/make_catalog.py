#!/usr/bin/env python3
"""Build a canonical catalog for a complete APK. Never signs unverified inputs
implicitly; the CI caller checks APK identity, native tests and official pins."""
import hashlib,json,pathlib,re,sys,time
pins,apk,cert,package,version_name,version_code,payload=sys.argv[1:]
p=json.loads(pathlib.Path(pins).read_text());a=pathlib.Path(apk)
assert re.fullmatch(r"36\.0\.[0-9]{1,4}",version_name) or (version_name=="37.0.0-rc.1" and version_code=="101001")
assert a.name==f"Obhodus-{version_name}-AWG-RC-arm64.apk"
assert 1024<=a.stat().st_size<=128*1024*1024
assert 100600<int(version_code)<110000
assert package=="org.proofkit.app.vpnflowpixel36updateawg"
now=int(time.time())
fields=[("channel","awg-rc"),("package",package),("versionCode",version_code),("versionName",version_name),
 ("awgTag",p["android"]["tag"]),("androidCommit",p["android"]["commit"]),("goTag",p["go"]["tag"]),("goCommit",p["go"]["commit"]),
 ("goSum",p["go"]["sum"]),("apkName",a.name),("apkSize",str(a.stat().st_size)),("apkSha256",hashlib.sha256(a.read_bytes()).hexdigest()),
 ("signerSha256",hashlib.sha256(pathlib.Path(cert).read_bytes()).hexdigest()),("issuedAt",str(now)),("expiresAt",str(now+14*86400))]
assert all(re.fullmatch(r"[ -~]+",value) for _,value in fields)
pathlib.Path(payload).write_bytes(("OBHODUS-AWG-CATALOG-V1\n"+"\n".join(f"{key}={value}" for key,value in fields)+"\n").encode("ascii"))
