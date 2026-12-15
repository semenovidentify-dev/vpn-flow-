"""Run extracted service callbacks on a JVM clock with a mock network selector."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PKG = "kotlin/org/olcbox/app/vpn"
DIGESTS = ("af433dcd5c823cfd7d950814d228e3cb785d13612058a7b96b16cbbfd5798e04",
           "7a9bd8d014d138766c6c1c9250c6d96912fa98319bee2b86ea7260ff15e302c1")


def run(app, updated):
    src = app / "sharedUI/src"
    service = src / "androidMain" / PKG / "service/OlcboxVpnService.kt"
    selector = src / "commonMain" / PKG / "UpstreamNetworkSelector.kt"
    assert hashlib.sha256(service.read_bytes()).hexdigest() == DIGESTS[int(updated)]
    text = service.read_text()

    def section(start, end):
        return text[text.index(start):text.index(end, text.index(start))]

    members = section("    private val networkCallback =", "    override fun onCreate()")
    members += section("    private fun requestTransportRecovery(", "    private fun refreshWakeLock(")
    members += section("    private fun scheduleTransportRetry(", "    private fun resetRecoveryState(")
    members += "    companion object {\n" + "\n".join(
        line for line in text.splitlines() if "private const val " in line and
        any(name in line for name in ("NETWORK_LOSS_GRACE_MS", "NETWORK_STABILITY_GRACE_MS",
                                      "RECONNECT_RETRY_BASE_DELAY_MS", "NETWORK_RETRY_BASE_DELAY_MS",
                                      "MAX_RECONNECT_BACKOFF_POWER", "RECONNECT_RETRY_MAX_DELAY_MS"))
    ) + "\n    }\n"
    members = members.replace("android.os.SystemClock.elapsedRealtime()", "clock.ms")
    helpers = text[text.index("private suspend fun awaitLoss332("):] if updated else ""
    fixture = (HERE / "ServiceFixture.kt").read_text().replace("    // SERVICE_MEMBERS", members)
    fixture = fixture.replace("// SERVICE_HELPERS", helpers).replace("UPDATED", str(updated).lower())
    coroutines = Path(shutil.which("kotlinc")).resolve().parents[1] / "lib/kotlinx-coroutines-core-jvm.jar"
    with tempfile.TemporaryDirectory() as work:
        kt = Path(work) / "Test.kt"
        kt.write_text(fixture)
        jar = Path(work) / "test.jar"
        subprocess.run(["kotlinc", "-cp", coroutines, kt, selector, "-include-runtime", "-d", jar], check=True)
        subprocess.run(["java", "-cp", f"{jar}:{coroutines}", "org.olcbox.app.vpn.TestKt"], check=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.flags.optimize:
        raise SystemExit("use <331 prepared app> <332 prepared app>, assertions enabled")
    run(Path(sys.argv[1]), False)
    run(Path(sys.argv[2]), True)
