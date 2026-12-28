#!/usr/bin/env python3
"""Resolve only official AmneziaWG release tags and their exact module pin.
No release assets/native executables are trusted or downloaded."""
import json,re,subprocess,sys,urllib.request,urllib.error,urllib.parse,pathlib,os
root=pathlib.Path(sys.argv[1]).resolve();tag_requested=sys.argv[2];out=pathlib.Path(sys.argv[3])
TAG=re.compile(r"v[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,9}\Z")
SHA=re.compile(r"[0-9a-f]{40}\Z")
SUM=re.compile(r"h1:[A-Za-z0-9+/]{43}=\Z")
def run(*a, cwd=None):return subprocess.check_output(a,cwd=cwd,text=True).strip()
def metadata(url):
 assert urllib.parse.urlsplit(url).netloc=="api.github.com" and url.startswith("https://api.github.com/")
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*args,**kwargs):raise ValueError("official GitHub metadata redirect refused")
 headers={"Accept":"application/vnd.github+json","User-Agent":"Obhodus-AWG-CI"}
 token=os.getenv("AWG_CI_METADATA_TOKEN")
 if token:headers["Authorization"]="Bearer "+token
 request=urllib.request.Request(url,headers=headers)
 try:result=urllib.request.build_opener(NoRedirect()).open(request,timeout=12)
 except urllib.error.HTTPError as error:
  if not token or error.code not in (401,403,404):raise
  headers.pop("Authorization",None)
  result=urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url,headers=headers),timeout=12)
 with result:
  if result.status!=200 or not result.geturl().startswith("https://api.github.com/"):raise ValueError("official GitHub metadata unavailable")
  raw=result.read(128*1024+1)
  if len(raw)>128*1024:raise ValueError("metadata too large")
  return json.loads(raw)
def resolve(repository,tag):
 assert TAG.fullmatch(tag)
 url=f"https://github.com/{repository}.git"
 raw=run("git","ls-remote","--tags",url,"refs/tags/"+tag,"refs/tags/"+tag+"^{}")
 rows=dict(line.split("\t")[::-1] for line in raw.splitlines())
 exact=rows.get("refs/tags/"+tag);peeled=rows.get("refs/tags/"+tag+"^{}")
 assert exact and SHA.fullmatch(exact)
 sha=peeled or exact
 assert SHA.fullmatch(sha)
 return url,sha
if tag_requested=="latest":path="latest"
else:
 assert TAG.fullmatch(tag_requested)
 path="tags/"+tag_requested
rel=metadata("https://api.github.com/repos/amnezia-vpn/amneziawg-android/releases/"+path)
tag=rel["tag_name"]
assert TAG.fullmatch(tag) and rel["draft"] is False and rel["prerelease"] is False
assert tag_requested=="latest" or tag_requested==tag
android_url,android_sha=resolve("amnezia-vpn/amneziawg-android",tag)
dest=root/"awg-official"
assert not dest.exists()
subprocess.check_call(["git","init",str(dest)])
subprocess.check_call(["git","fetch","--no-tags","--depth=1",android_url,android_sha],cwd=dest)
subprocess.check_call(["git","checkout","--detach","FETCH_HEAD"],cwd=dest)
assert run("git","rev-parse","HEAD",cwd=dest)==android_sha
mod=(dest/"tunnel/tools/libwg-go/go.mod").read_text()
req=re.findall(r"^\s*github\.com/amnezia-vpn/amneziawg-go/v3\s+(v[0-9.]+)\s*(?://.*)?$",mod,re.M)
assert len(req)==1 and TAG.fullmatch(req[0]),"unsupported official Go dependency format"
go_tag=req[0]
sums=(dest/"tunnel/tools/libwg-go/go.sum").read_text().splitlines()
prefix="github.com/amnezia-vpn/amneziawg-go/v3 "+go_tag+" "
matches=[line[len(prefix):] for line in sums if line.startswith(prefix)]
assert len(matches)==1 and SUM.fullmatch(matches[0]),"official Go checksum unavailable"
_,go_sha=resolve("amnezia-vpn/amneziawg-go",go_tag)
pins={"android":{"repository":"amnezia-vpn/amneziawg-android","tag":tag,"commit":android_sha},"go":{"repository":"amnezia-vpn/amneziawg-go","module":"github.com/amnezia-vpn/amneziawg-go/v3","tag":go_tag,"commit":go_sha,"sum":matches[0]}}
out.write_text(json.dumps(pins,sort_keys=True,indent=2)+"\n")
print("VERIFIED_OFFICIAL_AWG_RELEASE_PIN",tag,android_sha,go_tag,go_sha)
