#!/usr/bin/env python3
"""Verify immutable public CI source archives before archiving source-only evidence."""
import hashlib,io,json,pathlib,re,sys,tarfile,zipfile
tmp=pathlib.Path(sys.argv[1]);out=pathlib.Path(sys.argv[2])
def sha(b):return hashlib.sha256(b).hexdigest()
def checked(name,want):
 b=(tmp/name).read_bytes();assert sha(b)==want,(name,"digest")
 return b
def read_zip(data,allowed):
 with zipfile.ZipFile(io.BytesIO(data)) as z:
  ns=z.namelist();assert len(ns)==len(set(ns)) and set(ns)==set(allowed),ns
  assert all(not n.startswith("/") and ".." not in pathlib.PurePosixPath(n).parts and "\\" not in n for n in ns)
  assert all(i.file_size<64*1024*1024 for i in z.infolist())
  return {n:z.read(n) for n in ns}
previous=read_zip(checked("previous.zip","4e1edac402bdcdef801df8cf5ffb18a811e7a03a3a01fe6ea69e189ab2b45b1d"),["SHA256SUMS.txt","source.tar.gz"])
effective=read_zip(checked("effective.zip","cc0f687e675130ada4fe2d81250dc25f6f45ca2a0d41e04921677ea66a13ef20"),["SHA256SUMS.txt","source.tar.gz"])
source=effective["source.tar.gz"]
source_sha="3d87e26bfb1f9af517a3f07b178ee96dade9e1880a6dc585f12b8ee64fbbfb1e"
assert source==previous["source.tar.gz"] and sha(source)==source_sha
for v in [previous,effective]:
 assert v["SHA256SUMS.txt"].decode().strip()==source_sha+"  source.tar.gz"
print("SOURCE_35_7_1_35_7_2_BYTE_EQUAL")
text_secrets=re.compile(rb"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|[0-9]{8,12}:[A-Za-z0-9_-]{30,}")
known_sources=re.compile(r"sharedUI/src/(?:commonMain|androidMain|jvmAndroidMain|commonTest|jvmTest)/kotlin/[A-Za-z0-9_./-]+\.kt$")
known_resources=re.compile(r"sharedUI/src/commonMain/composeResources/(?:values(?:-[a-zA-Z-]+)?/strings\.xml|drawable(?:-[a-zA-Z-]+)?/[A-Za-z0-9_.-]+\.xml|font/[a-z_]+\.ttf|files/(?:xray/[A-Za-z0-9_-]+\.(?:txt|dat)|rules/[A-Za-z0-9_-]+\.srs))$")
manifest={}
with tarfile.open(fileobj=io.BytesIO(source),mode="r:gz") as t:
 members=t.getmembers()
 assert len(members)==len({m.name for m in members})==710
 for m in members:
  p=pathlib.PurePosixPath(m.name)
  assert not p.is_absolute() and ".." not in p.parts and "\\" not in m.name and len(m.name)<350
  assert m.isfile() or m.isdir()
  if m.isdir():
   assert m.name.startswith("sharedUI/src/") or m.name=="androidApp/src/main/res/xml" or m.name.startswith("androidApp/src/main/res/xml/")
   continue
  allowed=known_sources.fullmatch(m.name) or known_resources.fullmatch(m.name) or m.name in ("androidApp/src/main/AndroidManifest.xml","androidApp/proguard-rules.pro") or re.fullmatch(r"androidApp/src/main/res/xml/[A-Za-z0-9_.-]+\.xml",m.name)
  assert allowed,("not source allowlisted",m.name)
  data=t.extractfile(m).read()
  assert not text_secrets.search(data) if p.suffix in (".kt",".xml",".pro",".txt") else True
  manifest[m.name]={"size":len(data),"sha256":sha(data)}
assert len(manifest)==580 and sum(x["size"] for x in manifest.values())==8853957
frame=read_zip(checked("frame.zip","203677d8bec7d920c92506b7653bc129c37c59410a7c287635b2c337c1a0af26"),["SHA256SUMS","build.gradle.kts","frame.patch","shared.kts"])
patch=frame["frame.patch"]
patch_sha="26a544156563cf23e93912676068d325f709820cffc34cccf763978013f76981"
assert sha(patch)==patch_sha and frame["SHA256SUMS"].decode().strip()==patch_sha+"  frame.patch"
assert not text_secrets.search(patch)
paths=re.findall(rb"^diff --git a/(\S+) b/(\S+)$",patch,re.M)
assert len(paths)==42 and all(a==b and not a.startswith(b"/") and ".." not in pathlib.PurePosixPath(a.decode()).parts for a,b in paths)
binary_sections=[x for x in patch.split(b"diff --git ") if b"GIT binary patch" in x]
assert len(binary_sections)==1 and binary_sections[0].startswith(b"a/androidApp/src/main/res/drawable-nodpi/seasonal_launcher_raster_347.jpg ")
assert all(not x[0].endswith((b".apk",b".so",b".p12",b".jks",b".keystore",b".pem",b".key")) for x in paths)
unsigned=read_zip(checked("unsigned.zip","f94eea3ceb1c5b5a46fbf76cb69004458efd426b9424e52d44e83baf6bd202b5"),["SHA256SUMS.txt","VPNFlow-unsigned.apk","build-revisions.txt","source-commit.txt","tests.txt","verified-pins.json","version-code.txt","version-name.txt"])
for line in unsigned["SHA256SUMS.txt"].decode().splitlines():
 digest,name=line.split("  ",1);assert name in unsigned and sha(unsigned[name])==digest
assert unsigned["source-commit.txt"].decode().strip()=="97b54bec8fa3838f41c7dd400dc3f64699e9fad0"
assert unsigned["version-name.txt"].decode().strip()=="36.0.5"
apk=unsigned["VPNFlow-unsigned.apk"]
assert sha(apk)=="45d683b02a6ed42293be3626621386a2ffc475e3e5e2da10ed41fa36342eb1a9"
with zipfile.ZipFile(io.BytesIO(apk)) as z:
 ns=z.namelist();assert len(ns)==len(set(ns))
 native={n:{"size":z.getinfo(n).file_size,"sha256":sha(z.read(n))} for n in ns if n.startswith("lib/") and n.endswith(".so")}
assert len(native)==10 and all(n.startswith("lib/arm64-v8a/") for n in native)
assert native["lib/arm64-v8a/libghostlane_core.so"]["sha256"]=="ee1b0f6fb0a6f0b08439f9cd70f5d4fb55f615a315ec364b6723909a3888df55"
assert native["lib/arm64-v8a/libobhodus_youtube_dpi.so"]["sha256"]=="43cc0bd06d47a694b55a1b032f4e81e55ae8bb0c751e9fc070f1721deb2502c1"
out.mkdir(parents=True,exist_ok=True)
(out/"source.tar.gz").write_bytes(source)
(out/"frame.patch").write_bytes(patch)
(out/"source-files.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")
(out/"native-36.0.5.json").write_text(json.dumps({"apk_sha256":sha(apk),"artifact_id":18080228403,"source_commit":"97b54bec8fa3838f41c7dd400dc3f64699e9fad0","libraries":native},sort_keys=True,indent=2)+"\n")
files=["source.tar.gz","frame.patch","source-files.json","native-36.0.5.json"]
(out/"SHA256SUMS").write_text("".join(sha((out/n).read_bytes())+"  "+n+"\n" for n in files))
assert set(x.name for x in out.iterdir())==set(files+["SHA256SUMS"])
print("AWG_PUBLIC_SOURCE_FREEZE_VERIFIED",len(manifest),len(native))
