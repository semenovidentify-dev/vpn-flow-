"""Rebase the owner's frozen service overlay onto the exact final .11 tree."""
import hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
draft = here.parent / "network372"
root = Path(sys.argv[1]).resolve()
service = "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
def run(script, *args):
    subprocess.run([sys.executable, str(script), *args], check=True)

# The handoff was measured before the .7 CPU baseline overlay. Preserve its
# generation invalidation at STOP. No changed line in the handoff is discarded.
with tempfile.TemporaryDirectory() as tmp:
    layer = Path(tmp) / "layer"
    shutil.copytree(draft, layer)
    receipt = layer / "release-input.json"
    spec = json.loads(receipt.read_text())
    patch = layer / "combined372.patch"
    assert sha(patch) == spec["patch_sha256"] == "f1216d5ab0398a551fe33a1899f713d4751588ab298acab82f1398a4d581f0b7"
    spec["base_service_sha256"] = "29832cd57a490f594f9168515f2dd393a49eeaea6e1a6983f0dd5f09c8b63aca"
    assert sha(root/service) == spec["base_service_sha256"]
    s = patch.read_text()
    anchor = "         val cleanupGeneration = ++generation\n"
    assert s.count(anchor) == 1
    s = s.replace("@@ -3061,15 +3131,22 @@", "@@ -3061,16 +3131,23 @@")
    patch.write_text(s.replace(anchor, anchor+"         retireThreadCpuBaseline367()\n"))
    spec["patch_sha256"] = sha(patch)
    spec["expected_changed_source_sha256"][service] = "8e381bf9230bb7e678522efee1bd5912ad60f1c6c1a28ebe5efd717dea4fb946"
    receipt.write_text(json.dumps(spec))
    subprocess.run(["patch","--batch","--dry-run","--fuzz=0","-p1"],cwd=root,input=patch.read_bytes(),check=True)
    for part in ("network","updater","versions","raised_home","pearl_final"):
        run(layer/f"apply_{part}372.py",root)
    for part in ("source","versions","raised_home","pearl_final"):
        run(layer/f"verify_{part}372.py",root)
    run(layer/"verify_single_qs_source372.py",here.parents[2],root)
    run(layer/"verify_single_qs372.py",root/"androidApp/src/main/AndroidManifest.xml")
    print("RC37_FIVE_HANDOFF_LAYERS_RESTORED")
    original = root/(service+".orig")
    if original.exists():
        assert sha(original) == spec["base_service_sha256"]
        original.unlink()

changes = json.loads((here/"android.json").read_text())
for path, (before, after) in changes.items():
    assert sha(root/path)==before if before else not (root/path).exists(),path
for flag in (["--dry-run"], []):
    subprocess.run(["patch","--batch","--forward","--fuzz=0","-p1",*flag],
                   cwd=root,input=(here/"android.patch").read_bytes(),check=True)
for path, (before, after) in changes.items():
    assert sha(root/path)==after,path
assert (root/"sharedUI/src/androidMain/kotlin/org/olcbox/app/awgupdate/AwgUpdateContract.kt").read_bytes()==(here.parent/"update/AwgUpdateContract.kt").read_bytes()
print("RC37_FINAL_PATCH_AND_DIGESTS_PASS",len(changes))
