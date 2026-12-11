#!/usr/bin/env python3
"""321: explicit clipboard export, selectable scrubbed log and shared redaction."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pixel3614'))
from prepare_error_journal import SHEET, HOST, STRINGS, one, imports

COMMON = 'sharedUI/src/commonMain/kotlin/org/olcbox/app/'
MODEL = COMMON + 'ui/features/home/HomeScreenModel.kt'
SCRUB = COMMON + 'log/LogScrubber.kt'
EXPORT = COMMON + 'log/LogsExport.kt'
TEST = 'sharedUI/src/commonTest/kotlin/org/olcbox/app/log/JournalExportPrivacyTest.kt'
SCOPE = {SHEET, HOST, MODEL, SCRUB, EXPORT, TEST, *STRINGS}
KEYS = ('obhodus_journal_copy', 'obhodus_journal_copied', 'obhodus_journal_copy_failed')
LABELS = (
    ('Copy report', 'Report copied', 'Could not copy report'),
    ('Скопировать журнал', 'Журнал скопирован', 'Не удалось скопировать журнал'),
    ('复制报告', '报告已复制', '无法复制报告'),
    ('کپی گزارش', 'گزارش کپی شد', 'کپی گزارش انجام نشد'),
)

def patch_sheet(s):
    s = imports(s, ['androidx.compose.foundation.text.selection.SelectionContainer'] +
                ['multiplatform_app.sharedui.generated.resources.' + k for k in KEYS])
    s = one(s, '    onShareDiagnosticReport: () -> Unit,\n',
            '    onShareDiagnosticReport: () -> Unit,\n    onCopyDiagnosticReport: (String, String) -> Unit,\n')
    s = one(s, '                        onShare = onShareDiagnosticReport\n',
            '                        onShare = onShareDiagnosticReport,\n                        onCopy = onCopyDiagnosticReport\n')
    s = one(s, '    onShare: () -> Unit\n) {\n    // Observe',
            '    onShare: () -> Unit,\n    onCopy: (String, String) -> Unit\n) {\n    // Observe')
    s = one(s, '    val entries by OlcboxVpnState.logs.collectAsStateWithLifecycle()\n',
            '    val entries by OlcboxVpnState.logs.collectAsStateWithLifecycle()\n'
            '    val copied = stringResource(Res.string.obhodus_journal_copied)\n'
            '    val failed = stringResource(Res.string.obhodus_journal_copy_failed)\n')
    s = one(s, '''                org.olcbox.app.ui.features.home.components.LogLines(
                    logs = entries, modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(14.dp))''',
            '''                SelectionContainer {
                    org.olcbox.app.ui.features.home.components.LogLines(
                        logs = entries, modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(14.dp))
                }''')
    s = one(s, '            onClick = onShare, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),',
            '            onClick = { onCopy(copied, failed) }, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),')
    return one(s, '''        ) { Text(stringResource(Res.string.action_share)) }
        TextButton(onClick = { saveLauncher.launch("obhodus-report.txt") },
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(stringResource(Res.string.action_save), color = scheme.onSurface)
        }''', '''        ) { Text(stringResource(Res.string.obhodus_journal_copy)) }
        androidx.compose.foundation.layout.Row(Modifier.fillMaxWidth()) {
            TextButton(onClick = onShare, modifier = Modifier.weight(1f).heightIn(min = 48.dp)) {
                Text(stringResource(Res.string.action_share), color = scheme.onSurface)
            }
            TextButton(onClick = { saveLauncher.launch("obhodus-report.txt") },
                modifier = Modifier.weight(1f).heightIn(min = 48.dp)) {
                Text(stringResource(Res.string.action_save), color = scheme.onSurface)
            }
        }''')

def patch_host(s):
    return one(s, '            onShareDiagnosticReport = {\n', '''            onCopyDiagnosticReport = { copied, failed ->
                viewModel.onCopyDiagnosticReport(
                    onReport = { report ->
                        val clipboard = checkNotNull(context.getSystemService(android.content.ClipboardManager::class.java))
                        val clip = android.content.ClipData.newPlainText("Obhodus diagnostic report", report)
                        if (android.os.Build.VERSION.SDK_INT >= 24) {
                            clip.description.extras = android.os.PersistableBundle().apply {
                                putBoolean("android.content.extra.IS_SENSITIVE", true)
                            }
                        }
                        clipboard.setPrimaryClip(clip)
                        if (android.os.Build.VERSION.SDK_INT < 33) {
                            android.widget.Toast.makeText(context, copied, android.widget.Toast.LENGTH_SHORT).show()
                        }
                    },
                    onError = {
                        android.widget.Toast.makeText(context, failed, android.widget.Toast.LENGTH_SHORT).show()
                    }
                )
            },
            onShareDiagnosticReport = {
''')

def patch_model(s):
    return one(s, '    fun onShareLogs(\n', '''    /** Clipboard export has the same report builder as Share and Save. */
    fun onCopyDiagnosticReport(onReport: (String) -> Unit, onError: () -> Unit) {
        viewModelScope.launch {
            try {
                onReport(buildLogsExport(logs.value))
            } catch (cancelled: kotlin.coroutines.cancellation.CancellationException) {
                throw cancelled
            } catch (_: Exception) {
                onError()
            }
        }
    }

    fun onShareLogs(
''')

def patch_scrub(s):
    s = one(s, '        out = CRYPT_LINK.replace(out, "<link>")',
            '        out = CRYPT_LINK.replace(out, "<link>")\n'
            '        out = INSTALL_ID.replace(out, "<id>")')
    return one(s, '        private val UUID = Regex(', r'''        private val INSTALL_ID = Regex("""(?i)\binstall-[a-z0-9_-]+\b""")

        private val UUID = Regex(''')

def patch_export(s):
    return one(s, 'appendLine("${index + 1}. $line")',
               'appendLine("${index + 1}. ${LogScrubber.default.scrub(line)}")')

KOTLIN_TEST = '''package org.olcbox.app.log

import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class JournalExportPrivacyTest {
    @Test fun journalMasksConnectionUriAndInstallIdInBothSections() {
        val uri = "olcrtc://mtslink?vp8channel@https://example.invalid/j/test#synthetic_key"
        val id = "install-synthetic123456"
        val lines = listOf("link=" + uri, "session opened (device=" + id + ")")
        val report = LogsExport.build(lines, lines, null)
        for (secret in listOf(uri, "synthetic_key", id, "example.invalid")) {
            assertFalse(report.contains(secret))
        }
        assertTrue(report.contains("<link>"))
        assertTrue(report.contains("device=<id>"))
        assertTrue(report.contains("session opened"))
    }

    @Test fun journalKeepsUsefulEventsAndWorksWhenEmpty() {
        val report = LogsExport.build(listOf("VPN tunnel established", "startup total=3391"), emptyList(), null)
        assertTrue(report.contains("VPN tunnel established"))
        assertTrue(report.contains("total=3391"))
        assertTrue(LogsExport.build(emptyList(), emptyList(), null).contains("Entries: 0"))
    }

    @Test fun journalScrubberMasksInstallationAtSource() {
        val clean = LogScrubber.default.scrub("session opened (device=install-synthetic123456)")
        assertTrue(clean.contains("device=<id>"))
        assertFalse(clean.contains("synthetic123456"))
    }
}
'''

def patch_strings(s, labels):
    assert len(labels) == len(KEYS) and all(t.strip() for t in labels)
    before = ET.fromstring(s)
    assert not any(e.get('name') in KEYS for e in before)
    out = one(s, '</resources>', ''.join(
        '    <string name="%s">%s</string>\n' % (key, value)
        for key, value in zip(KEYS, labels)) + '</resources>')
    ET.fromstring(out)
    return out

def apply(root):
    paths = {p: fn((root / p).read_text()) for p, fn in [
        (SHEET, patch_sheet), (HOST, patch_host), (MODEL, patch_model),
        (SCRUB, patch_scrub), (EXPORT, patch_export)]}
    for path, labels in zip(STRINGS, LABELS):
        paths[path] = patch_strings((root / path).read_text(), labels)
    catalogs = [{e.get('name') for e in ET.fromstring(paths[p]) if e.tag in ('string', 'plurals')} for p in STRINGS]
    assert all(c == catalogs[0] for c in catalogs)
    assert not (root / TEST).exists()
    paths[TEST] = KOTLIN_TEST
    assert paths.keys() == SCOPE
    # Guard the common builder and the two existing export routes.
    model = paths[MODEL]
    assert model.count('buildLogsExport(logs.value)') == 3
    assert 'logExporter.writeLogs(target, content)' in model
    assert 'logExporter.shareLogs(content)' in model
    assert 'LogsExport.build(vpnManager, logs)' in model
    for p, s in paths.items():
        (root / p).write_text(s)
    print('OBHODUS_321_JOURNAL_SOURCE PASS', len(paths))

def self_test():
    from test_prepare_error_journal import SHEET_FIXTURE, HOST_FIXTURE
    from prepare_error_journal import patch_sheet as sheet320, patch_host as host320
    s = patch_sheet(sheet320(SHEET_FIXTURE))
    h = patch_host(host320(HOST_FIXTURE))
    assert s.count('onCopy(copied, failed)') == 1
    assert s.count('SelectionContainer {') == 1
    assert 'TextButton(onClick = onShare' in s
    assert 'CreateDocument("text/plain")' in s
    assert 'onReport = { report ->' in h
    assert 'newPlainText("Obhodus diagnostic report", report)' in h
    assert 'clipboard.setPrimaryClip(clip)' in h
    assert 'viewModel.onShareLogs(notify, notify)' in h
    assert 'viewModel.onSaveLogsToFile(target, notify, notify)' in h
    for labels in LABELS:
        assert all(k in patch_strings('<resources></resources>', labels) for k in KEYS)
    assert 'INSTALL_ID.replace' in patch_scrub('        out = CRYPT_LINK.replace(out, "<link>")\n        private val UUID = Regex(')
    assert 'onReport(buildLogsExport(logs.value))' in patch_model('    fun onShareLogs(\n')
    assert 'LogScrubber.default.scrub(line)' in patch_export('appendLine("${index + 1}. $line")')
    print('OBHODUS_321_FIXTURE PASS')

def verify_tests(root):
    expected = {'journalMasksConnectionUriAndInstallIdInBothSections',
                'journalKeepsUsefulEventsAndWorksWhenEmpty',
                'journalScrubberMasksInstallationAtSource'}
    passed = set()
    for path in root.glob('TEST-*JournalExportPrivacyTest.xml'):
        for case in ET.parse(path).iter('testcase'):
            name = case.get('name', '').split('(')[0].split('[')[0]
            if name in expected:
                assert all(case.find(k) is None for k in ('failure', 'error', 'skipped')), case.attrib
                passed.add(name)
    assert passed == expected, expected - passed
    print('OBHODUS_321_JVM_TESTS PASS', sorted(passed))

if __name__ == '__main__':
    if sys.flags.optimize:
        raise SystemExit('321 requires assertions')
    if sys.argv[1] == '--self-test':
        self_test()
    elif sys.argv[1] == '--verify-tests':
        verify_tests(Path(sys.argv[2]))
    else:
        apply(Path(sys.argv[1]))
