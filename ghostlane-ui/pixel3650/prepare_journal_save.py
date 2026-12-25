#!/usr/bin/env python3
"""350: keep journal CreateDocument registry owner alive above the transient sheet.
Only two Android Compose sources change. No manifest, permissions, native, or report content changes."""
from pathlib import Path
import sys
UI = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/"
SHEET = UI + "AndroidAppSettingsSheets.kt"
HOST = UI + "AndroidMainScreen.kt"
SCOPE = {SHEET, HOST}

def one(s,a,b):
    if s.count(a) != 1:
        raise AssertionError((a[:100],s.count(a)))
    return s.replace(a,b,1)

def patch_sheet(s):
    s = one(s, "onSaveDiagnosticReport: (android.net.Uri) -> Unit,", "onSaveDiagnosticReport: () -> Unit,")
    a=s.index("private fun ObhodusErrorJournal(")
    assert a>=0
    pre,part=s[:a],s[a:]
    part=one(part,"    onSave: (android.net.Uri) -> Unit,","    onSave: () -> Unit,")
    part=one(part,'''    val saveLauncher = androidx.activity.compose.rememberLauncherForActivityResult(
        androidx.activity.result.contract.ActivityResultContracts.CreateDocument("text/plain")
    ) { uri -> if (uri != null) onSave(uri) }
''',"")
    part=one(part,'TextButton(onClick = { saveLauncher.launch("obhodus-report.txt") },','TextButton(onClick = onSave,')
    assert "onSave = onSaveDiagnosticReport" in pre+part
    return pre+part

def patch_host(s):
    anchor='    val filePickerLauncher = rememberLauncherForActivityResult(\n'
    s=one(s,anchor,'''    // Keep this document-result registration in the stable screen host.
    // The settings journal route can leave composition while Android owns
    // the foreground. Registering there risked a lost document result.
    val obhodusJournalSaveLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("text/plain")
    ) { uri: Uri? ->
        if (uri != null) {
            val notify: (String) -> Unit = { message ->
                android.widget.Toast.makeText(context, message, android.widget.Toast.LENGTH_SHORT).show()
            }
            viewModel.onSaveLogsToFile(uri, notify, notify)
        }
    }

'''+anchor)
    s=one(s,'''            onSaveDiagnosticReport = { target ->
                val notify: (String) -> Unit = { message ->
                    android.widget.Toast.makeText(context, message, android.widget.Toast.LENGTH_SHORT).show()
                }
                viewModel.onSaveLogsToFile(target, notify, notify)
            },
''','''            onSaveDiagnosticReport = {
                obhodusJournalSaveLauncher.launch("obhodus-report.txt")
            },
''')
    assert s.index("val obhodusJournalSaveLauncher") < s.index("onSaveDiagnosticReport = {")
    assert s.count("obhodusJournalSaveLauncher.launch(")==1
    return s

def apply(root):
    root=Path(root)
    originals={p:(root/p).read_text() for p in SCOPE}
    changed={SHEET:patch_sheet(originals[SHEET]),HOST:patch_host(originals[HOST])}
    assert all(changed[p]!=originals[p] for p in SCOPE)
    for p,s in changed.items():
        (root/p).write_text(s)
        print("OBHODUS_350_JOURNAL_SAVE_SCOPE",p)
    print("OBHODUS_350_JOURNAL_SAVE_SOURCE PASS")

if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    apply(sys.argv[1])
