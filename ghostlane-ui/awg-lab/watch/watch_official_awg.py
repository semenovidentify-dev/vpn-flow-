#!/usr/bin/env python3
"""Read-only official release watcher; builds only on verified newer tag.
No publish, token delivery, server changes or secret access."""
import hashlib,io,json,os,pathlib,re,subprocess,sys,urllib.parse,urllib.request,zipfile
TAG=re.compile(r"v[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,9}\Z")
SHA=re.compile(r"[0-9a-f]{40}\Z")
ARTIFACT=re.compile(r"Obhodus-36\.0\.([1-9][0-9]{0,3})-AWG-RC-verified-arm64\Z")
BRANCH="audit/obhodus-36-0-1-awg-update-rc"
BASE_TAG="v3.1.20260814"
BASE_COMMIT="5c16489e2cd9ed3a0a7a27c7445bba5238132f86"
BASE_PATCH=1
def key(tag):
 if not TAG.fullmatch(tag):raise ValueError("invalid upstream tag")
 return tuple(map(int,tag[1:].split(".")))
def decision(current,current_sha,latest,latest_sha,patch,run_number,dry):
 if not SHA.fullmatch(current_sha) or not SHA.fullmatch(latest_sha):raise ValueError("invalid commit")
 if key(latest)==key(current) and latest_sha!=current_sha:raise ValueError("official existing tag moved; manual review required")
 if key(latest)<=key(current):return False,patch
 next_patch=max(patch+1,run_number+1)
 if next_patch>9999:raise ValueError("RC patch limit; manual version review required")
 return not dry,next_patch
def gh(path):
 return json.loads(subprocess.check_output(["gh","api",path],text=True))
def official_latest():
 request=urllib.request.Request("https://api.github.com/repos/amnezia-vpn/amneziawg-android/releases/latest",headers={"Accept":"application/vnd.github+json","User-Agent":"Obhodus-AWG-watch"})
 with urllib.request.urlopen(request,timeout=12) as result:
  data=result.read(128*1024+1)
  if len(data)>128*1024 or not result.geturl().startswith("https://api.github.com/"):raise ValueError("invalid official metadata")
  r=json.loads(data)
 tag=r["tag_name"];key(tag)
 if r["draft"] or r["prerelease"]:raise ValueError("unapproved release")
 raw=subprocess.check_output(["git","ls-remote","--tags","https://github.com/amnezia-vpn/amneziawg-android.git","refs/tags/"+tag,"refs/tags/"+tag+"^{}"],text=True)
 rows=dict(line.split("\t")[::-1] for line in raw.splitlines())
 sha=rows.get("refs/tags/"+tag+"^{}") or rows.get("refs/tags/"+tag)
 if not sha or not SHA.fullmatch(sha):raise ValueError("official commit unavailable")
 return tag,sha
def latest_candidate(repo):
 # Recent private artifact history, not public releases. The version floor
 # also uses scheduler run number so retention expiry never reuses a code.
 pages=[]
 for page in range(1,6):
  r=gh(f"repos/{repo}/actions/artifacts?per_page=100&page={page}")
  entries=r.get("artifacts",[]);pages.extend(entries)
  if len(entries)<100:break
 matches=[a for a in pages if not a.get("expired") and ARTIFACT.fullmatch(a.get("name",""))]
 matches.sort(key=lambda a:(int(ARTIFACT.fullmatch(a["name"])[1]),a.get("created_at","")),reverse=True)
 for a in matches:
  run=a.get("workflow_run") or {}
  rid=run.get("id")
  if not rid:continue
  info=gh(f"repos/{repo}/actions/runs/{rid}")
  path=info.get("path","").split("@",1)[0]
  if info.get("conclusion")!="success" or path not in [".github/workflows/obhodus-awg-update-rc.yml",".github/workflows/obhodus-awg-upstream-watch.yml"]:continue
  if int(a.get("size_in_bytes",0)) not in range(1,100*1024*1024):continue
  digest=a.get("digest","")
  if not re.fullmatch("sha256:[0-9a-f]{64}",digest):continue
  # Read only one verified candidate archive (bounded metadata/digest check).
  raw=subprocess.check_output(["gh","api",f"repos/{repo}/actions/artifacts/{a['id']}/zip"])
  if len(raw)>100*1024*1024 or hashlib.sha256(raw).hexdigest()!=digest[7:]:raise ValueError("candidate artifact digest mismatch")
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   name="verified-pins.json"
   entry=z.getinfo(name)
   if entry.file_size>16384:raise ValueError("candidate metadata too large")
   p=json.loads(z.read(name))
  tag=p["android"]["tag"];sha=p["android"]["commit"];key(tag)
  if not SHA.fullmatch(sha):raise ValueError("candidate pin invalid")
  return tag,sha,int(ARTIFACT.fullmatch(a["name"])[1]),a["id"]
 return BASE_TAG,BASE_COMMIT,BASE_PATCH,0
def main():
 repo=os.environ["GITHUB_REPOSITORY"]
 source=gh(f"repos/{repo}/branches/{urllib.parse.quote(BRANCH,safe='')}")["commit"]["sha"]
 if not SHA.fullmatch(source):raise ValueError("RC source head not verified")
 current,sha,patch,artifact=latest_candidate(repo)
 latest,latest_sha=official_latest()
 dry=os.environ.get("AWG_WATCH_DRY_RUN","true").lower()!="false"
 build,next_patch=decision(current,sha,latest,latest_sha,patch,int(os.environ["GITHUB_RUN_NUMBER"]),dry)
 with open(os.environ["GITHUB_OUTPUT"],"a") as out:
  for k,v in {"build":str(build).lower(),"tag":latest,"patch":str(next_patch),"source_ref":source}.items():out.write(f"{k}={v}\n")
 result=f"Official {latest} ({latest_sha}); verified private candidate {current} ({sha}), artifact {artifact}; dry-run={dry}; need-build={build}; next patch={next_patch}"
 print(result)
 with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out:out.write("## AWG private upstream watch\n"+result+"\nNo publication performed.\n")
if __name__=="__main__":main()
