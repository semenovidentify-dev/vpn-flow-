import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
from prepare_error_journal import (patch_sheet, patch_host, patch_strings, apply,
                                   SHEET, HOST, STRINGS, BADGES, LABELS, KEYS)

# Exact anchors from the pinned 319 generation scripts. This is a fixture,
# not a complete Android tree; CI applies to the actual composed tree.
SHEET_FIXTURE = '''package org.olcbox.app.ui.activities

import androidx.lifecycle.compose.collectAsStateWithLifecycle
@Composable
internal fun AppSettingsSheet(
    onDismiss: () -> Unit,
) {
    BackHandler {
        route = when (route) {
            is AppSettingsRoute.AppList -> AppSettingsRoute.SplitTunneling
            else -> AppSettingsRoute.Hub
        }
    }
    when (currentRoute) {
                    AppSettingsRoute.Hub -> AppSettingsHubContent(
                        serverContent = serverContent,
                    )
                    AppSettingsRoute.ConnectionSettings -> ConnectionSettingsContent(
                        serverContent = { if (directSettings) serverContent() },
                    )
                    AppSettingsRoute.Updates -> UpdatesSettingsContent(
                    )
    }
}
@Composable
private fun AppSettingsHubContent(
    serverContent: @Composable () -> Unit,
) {
        serverContent()
        SettingsNavigationRow()
}
@Composable
private fun ConnectionSettingsContent(
    serverContent: @Composable () -> Unit,
) {
    if (directSettings) {
                PdfSettingsRow(stringResource(Res.string.updates_title),
                    "version", ObhodusPdfIcons.Download, true) {}
    }
}
private fun PdfSettingsRow() {
        val badge = when (icon) {
            ObhodusPdfIcons.Download -> if (dark) Res.drawable.obhodus_menu_updates_dark else Res.drawable.obhodus_menu_updates
            else -> null
        }
}
private sealed class AppSettingsRoute(val depth: Int) {
    object Updates : AppSettingsRoute(1)
}
'''
HOST_FIXTURE = '''package org.olcbox.app.ui.activities
        AppSettingsSheet(
            onDismiss = { settleSettings(false) },
        )
'''


class JournalOverlayTest(unittest.TestCase):
    def test_both_menu_routes_and_back(self):
        s = patch_sheet(SHEET_FIXTURE)
        self.assertEqual(s.count('onDiagnosticsClick = { route = AppSettingsRoute.ErrorJournal }'), 2)
        self.assertEqual(s.count('PkIcons.History, true, onDiagnosticsClick)'), 2)
        self.assertEqual(s.count('if (directSettings) AppSettingsRoute.ConnectionSettings else AppSettingsRoute.Hub'), 2)
        self.assertEqual(s.count('object ErrorJournal : AppSettingsRoute(1)'), 1)

    def test_local_report_and_empty_state(self):
        s = patch_sheet(SHEET_FIXTURE)
        self.assertEqual(s.count('OlcboxVpnState.logs.collectAsStateWithLifecycle()'), 1)
        self.assertIn('if (entries.isEmpty())', s)
        self.assertIn('onClick = onShare', s)
        self.assertIn('saveLauncher.launch("obhodus-report.txt")', s)
        self.assertNotIn('enabled = entries.isNotEmpty()', s)
        self.assertNotIn('LaunchedEffect(', s)
        h = patch_host(HOST_FIXTURE)
        self.assertIn('viewModel.onShareLogs(notify, notify)', h)
        self.assertIn('viewModel.onSaveLogsToFile(target, notify, notify)', h)

    def test_strict_anchor_and_reapply(self):
        with self.assertRaises(ValueError):
            patch_sheet(SHEET_FIXTURE.replace('object Updates : AppSettingsRoute(1)', ''))
        with self.assertRaises(ValueError):
            patch_sheet(patch_sheet(SHEET_FIXTURE))
        with self.assertRaises(ValueError):
            patch_host(HOST_FIXTURE * 2)

    def test_resource_keys(self):
        self.assertEqual(len(LABELS), 4)
        self.assertEqual({p.split('/')[-2] for p in STRINGS}, {'values', 'values-ru', 'values-zh', 'values-fa'})
        with self.assertRaises(ValueError):
            patch_strings('<resources></resources>', LABELS[0][:-1])
        for labels in LABELS:
            out = patch_strings('<resources>\n</resources>', labels)
            self.assertEqual({e.get('name') for e in ET.fromstring(out)}, set(KEYS))
            with self.assertRaises(ValueError):
                patch_strings(out, labels)

    def test_translation_mismatch_rejected_before_writing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name, value in [(SHEET, SHEET_FIXTURE), (HOST, HOST_FIXTURE),
                                *((p, '<resources>\n</resources>') for p in STRINGS)]:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(value)
            (root / STRINGS[-1]).write_text('<resources><string name="extra">x</string></resources>')
            with self.assertRaisesRegex(ValueError, 'translation keys differ'):
                apply(root)
            self.assertEqual((root / SHEET).read_text(), SHEET_FIXTURE)
            self.assertFalse((root / BADGES[0]).exists())

    def test_eight_files_and_no_partial_write_on_preflight_failure(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name, value in [(SHEET, SHEET_FIXTURE), (HOST, HOST_FIXTURE),
                                *((p, '<resources>\n</resources>') for p in STRINGS)]:
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(value)
            (root / BADGES[0]).parent.mkdir(parents=True)
            (root / BADGES[0]).write_text('existing')
            with self.assertRaises(ValueError):
                apply(root)
            self.assertEqual((root / SHEET).read_text(), SHEET_FIXTURE)
            (root / BADGES[0]).unlink()
            apply(root)
            self.assertEqual(len([p for p in root.rglob('*') if p.is_file()]), 8)
            for p in BADGES:
                self.assertEqual(ET.fromstring((root / p).read_text()).tag, 'vector')


if __name__ == '__main__':
    unittest.main()
