#!/usr/bin/env python3
"""Permit only the explicitly selected, redacted journal document export.
The generic personal-client export/share guard remains in place.
No manifest, permissions, native source or log content change.
"""
from pathlib import Path
import sys

MODEL = "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenModel.kt"
HOST = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt"
APP = "androidApp/src/main/kotlin/org/olcbox/app/AppActivity.kt"
SCOPE = {MODEL, HOST}
OLD = """    fun onSaveLogsToFile(
        target: Any,
        onSaved: (String) -> Unit = {},
        onError: (String) -> Unit = {}
    ) {
        viewModelScope.launch {
            if (personalClient) {
                onError(getString(Res.string.logs_save_failed))
                return@launch
            }
"""
NEW = """    fun onSaveLogsToFile(
        target: Any,
        onSaved: (String) -> Unit = {},
        onError: (String) -> Unit = {}
    ) = saveReportToSelectedFile(target, onSaved, onError, explicitJournal = false)

    // The user's explicit journal Save selects a local document through SAF.
    // Generic personal-client log export and sharing remain restricted.
    fun onSaveDiagnosticReport(
        target: Any,
        onSaved: (String) -> Unit,
        onError: (String) -> Unit
    ) = saveReportToSelectedFile(target, onSaved, onError, explicitJournal = true)

    private fun saveReportToSelectedFile(
        target: Any,
        onSaved: (String) -> Unit,
        onError: (String) -> Unit,
        explicitJournal: Boolean
    ) {
        viewModelScope.launch {
            if (personalClient && !explicitJournal) {
                onError(getString(Res.string.logs_save_failed))
                return@launch
            }
"""

def one(s, a, b):
    assert s.count(a) == 1, (a[:100], s.count(a))
    return s.replace(a,b,1)

def patch_model(s):
    original_share = s[s.index("    fun onShareLogs("):]
    assert "if (personalClient)" in original_share[:600]
    assert "logExporter.shareLogs(content)" in original_share[:1000]
    assert "logExporter.writeLogs(target, content)" in s
    out = one(s, OLD, NEW)
    assert out[out.index("    fun onShareLogs("):] == original_share
    assert out.count("logExporter.writeLogs(target, content)") == 1
    assert out.count("buildLogsExport(logs.value)") == s.count("buildLogsExport(logs.value)")
    assert out.count("explicitJournal = true") == 1
    return out

def patch_host(s):
    assert "val obhodusJournalSaveLauncher" in s
    return one(s, "viewModel.onSaveLogsToFile(uri, notify, notify)",
               "viewModel.onSaveDiagnosticReport(uri, notify, notify)")

def apply(root):
    root = Path(root)
    assert "personalClient = true" in (root/APP).read_text()
    original = {p:(root/p).read_text() for p in SCOPE}
    changed = {MODEL:patch_model(original[MODEL]), HOST:patch_host(original[HOST])}
    assert all(original[p] != changed[p] for p in SCOPE)
    for p,s in changed.items():
        (root/p).write_text(s)
        print("OBHODUS_351_DIAGNOSTIC_SCOPE",p)
    print("OBHODUS_351_EXPLICIT_SAVE_GUARD PASS")

if __name__ == "__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    apply(sys.argv[1])
