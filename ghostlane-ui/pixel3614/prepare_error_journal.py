#!/usr/bin/env python3
"""320: expose the existing bounded, scrubbed Android log and report export."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

UI = 'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/'
SHEET = UI + 'AndroidAppSettingsSheets.kt'
HOST = UI + 'AndroidMainScreen.kt'
RES = 'sharedUI/src/commonMain/composeResources/'
STRINGS = tuple(RES + folder + '/strings.xml' for folder in ('values', 'values-ru', 'values-zh', 'values-fa'))
BADGES = (RES + 'drawable/obhodus_menu_journal.xml', RES + 'drawable/obhodus_menu_journal_dark.xml')


def one(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f'Unexpected 320 anchor ({s.count(old)}): {old[:120]}')
    return s.replace(old, new, 1)


def imports(s, names):
    for name in names:
        line = 'import ' + name + '\n'
        if line not in s:
            pos = s.index('\n', s.index('package ')) + 1
            s = s[:pos] + '\n' + line + s[pos:]
    return s


ROW = '''PdfSettingsRow(stringResource(Res.string.obhodus_error_journal),
                    stringResource(Res.string.obhodus_error_journal_summary),
                    PkIcons.History, true, onDiagnosticsClick)'''

SCREEN = '''
@Composable
private fun ObhodusErrorJournal(
    onBack: () -> Unit,
    onSave: (android.net.Uri) -> Unit,
    onShare: () -> Unit
) {
    // Observe the existing bounded journal only while this route is visible.
    val entries by OlcboxVpnState.logs.collectAsStateWithLifecycle()
    val saveLauncher = androidx.activity.compose.rememberLauncherForActivityResult(
        androidx.activity.result.contract.ActivityResultContracts.CreateDocument("text/plain")
    ) { uri -> if (uri != null) onSave(uri) }
    val scheme = MaterialTheme.colorScheme
    Column(Modifier.fillMaxSize().padding(horizontal = 20.dp).padding(bottom = 24.dp)) {
        org.olcbox.app.ui.components.FlowSettingsDetailHeader(
            title = stringResource(Res.string.obhodus_error_journal), onBack = onBack)
        Spacer(Modifier.height(12.dp))
        Surface(modifier = Modifier.fillMaxWidth().weight(1f),
            shape = RoundedCornerShape(20.dp), color = scheme.surfaceContainerLow) {
            if (entries.isEmpty()) {
                Box(Modifier.fillMaxSize().padding(16.dp), contentAlignment = Alignment.Center) {
                    Text(stringResource(Res.string.obhodus_error_journal_empty),
                        color = scheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
                }
            } else {
                org.olcbox.app.ui.features.home.components.LogLines(
                    logs = entries, modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(14.dp))
            }
        }
        Spacer(Modifier.height(12.dp))
        Text(stringResource(Res.string.obhodus_error_journal_privacy),
            color = scheme.onSurfaceVariant, style = MaterialTheme.typography.bodySmall)
        Spacer(Modifier.height(12.dp))
        // Metadata is useful even if no VPN events have been recorded yet.
        androidx.compose.material3.OutlinedButton(
            onClick = onShare, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
            shape = RoundedCornerShape(28.dp), border = BorderStroke(2.dp, scheme.onSurface),
            colors = androidx.compose.material3.ButtonDefaults.outlinedButtonColors(contentColor = scheme.onSurface)
        ) { Text(stringResource(Res.string.action_share)) }
        TextButton(onClick = { saveLauncher.launch("obhodus-report.txt") },
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(stringResource(Res.string.action_save), color = scheme.onSurface)
        }
    }
}
'''


def patch_sheet(s):
    if 'ObhodusErrorJournal(' in s or 'object ErrorJournal' in s:
        raise ValueError('320 journal already applied')
    s = imports(s, ['androidx.lifecycle.compose.collectAsStateWithLifecycle',
                    'multiplatform_app.sharedui.generated.resources.action_save',
                    'multiplatform_app.sharedui.generated.resources.action_share'] +
                ['multiplatform_app.sharedui.generated.resources.' + key for key in (
                    'obhodus_error_journal', 'obhodus_error_journal_summary',
                    'obhodus_error_journal_empty', 'obhodus_error_journal_privacy',
                    'obhodus_menu_journal', 'obhodus_menu_journal_dark')])
    s = one(s, '    onDismiss: () -> Unit,\n', '    onDismiss: () -> Unit,\n    onShareDiagnosticReport: () -> Unit,\n    onSaveDiagnosticReport: (android.net.Uri) -> Unit,\n')
    back = 'if (directSettings) AppSettingsRoute.ConnectionSettings else AppSettingsRoute.Hub'
    s = one(s, '            is AppSettingsRoute.AppList -> AppSettingsRoute.SplitTunneling',
            '            AppSettingsRoute.ErrorJournal -> ' + back + '\n            is AppSettingsRoute.AppList -> AppSettingsRoute.SplitTunneling')
    s = one(s, '                    AppSettingsRoute.Updates -> UpdatesSettingsContent(',
            '                    AppSettingsRoute.ErrorJournal -> ObhodusErrorJournal(\n'
            '                        onBack = { route = ' + back + ' },\n'
            '                        onSave = onSaveDiagnosticReport,\n'
            '                        onShare = onShareDiagnosticReport\n'
            '                    )\n\n                    AppSettingsRoute.Updates -> UpdatesSettingsContent(')
    s = one(s, '    object Updates : AppSettingsRoute(1)', '    object ErrorJournal : AppSettingsRoute(1)\n    object Updates : AppSettingsRoute(1)')
    for name in ('AppSettingsHubContent', 'ConnectionSettingsContent'):
        s = one(s, '                    AppSettingsRoute.' + ('Hub' if name == 'AppSettingsHubContent' else 'ConnectionSettings') + ' -> ' + name + '(\n',
                '                    AppSettingsRoute.' + ('Hub' if name == 'AppSettingsHubContent' else 'ConnectionSettings') + ' -> ' + name + '(\n                        onDiagnosticsClick = { route = AppSettingsRoute.ErrorJournal },\n')
        s = one(s, 'private fun ' + name + '(\n', 'private fun ' + name + '(\n    onDiagnosticsClick: () -> Unit,\n')
    a = s.index('private fun AppSettingsHubContent(')
    b = s.index('\n@Composable', a)
    part = s[a:b]
    part = one(part, '        serverContent()\n', '        serverContent()\n        ' + ROW + '\n')
    s = s[:a] + part + s[b:]
    s = one(s, '                PdfSettingsRow(stringResource(Res.string.updates_title),',
            '                ' + ROW + '\n                PdfSettingsRow(stringResource(Res.string.updates_title),')
    s = one(s, '            ObhodusPdfIcons.Download -> if (dark) Res.drawable.obhodus_menu_updates_dark else Res.drawable.obhodus_menu_updates',
            '            PkIcons.History -> if (dark) Res.drawable.obhodus_menu_journal_dark else Res.drawable.obhodus_menu_journal\n'
            '            ObhodusPdfIcons.Download -> if (dark) Res.drawable.obhodus_menu_updates_dark else Res.drawable.obhodus_menu_updates')
    return s + '\n' + SCREEN


def patch_host(s):
    return one(s, '            onDismiss = { settleSettings(false) },\n', '''            onDismiss = { settleSettings(false) },
            onShareDiagnosticReport = {
                val notify: (String) -> Unit = { message ->
                    android.widget.Toast.makeText(context, message, android.widget.Toast.LENGTH_SHORT).show()
                }
                viewModel.onShareLogs(notify, notify)
            },
            onSaveDiagnosticReport = { target ->
                val notify: (String) -> Unit = { message ->
                    android.widget.Toast.makeText(context, message, android.widget.Toast.LENGTH_SHORT).show()
                }
                viewModel.onSaveLogsToFile(target, notify, notify)
            },
''')


LABELS = (
    ('Error journal', 'Connection events and diagnostic report', 'No events recorded yet. You can still export device and version information.', 'Review the report before sharing. Connection links and known sensitive fields are masked; nothing is sent automatically.'),
    ('Журнал ошибок', 'События подключения и отчёт', 'Событий пока нет. Можно сохранить отчёт с данными устройства и версии.', 'Перед отправкой проверьте отчёт. Ссылки подключения и известные чувствительные поля скрываются. Автоматической отправки нет.'),
    ('错误日志', '连接事件和诊断报告', '暂时没有记录到事件。仍可导出设备和版本信息。', '分享前请检查报告。连接链接和已知敏感字段会被隐藏，不会自动发送。'),
    ('گزارش خطاها', 'رویدادهای اتصال و گزارش عیب‌یابی', 'هنوز رویدادی ثبت نشده است. همچنان می‌توانید اطلاعات دستگاه و نسخه را صادر کنید.', 'پیش از اشتراک‌گذاری، گزارش را بررسی کنید. پیوندهای اتصال و فیلدهای حساس شناخته‌شده پنهان می‌شوند. هیچ داده‌ای به‌طور خودکار ارسال نمی‌شود.'),
)
KEYS = ('obhodus_error_journal', 'obhodus_error_journal_summary', 'obhodus_error_journal_empty', 'obhodus_error_journal_privacy')


def patch_strings(s, labels):
    if len(labels) != len(KEYS) or not all(v.strip() for v in labels):
        raise ValueError('320 incomplete translation')
    before = ET.fromstring(s)
    if any(n.get('name') in KEYS for n in before):
        raise ValueError('320 duplicate resource key')
    addition = ''.join(f'    <string name="{k}">{v}</string>\n' for k, v in zip(KEYS, labels))
    out = one(s, '</resources>', addition + '</resources>')
    ET.fromstring(out)
    return out


def badge(background, ink):
    return f'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="32dp" android:height="32dp" android:viewportWidth="32" android:viewportHeight="32">
    <path android:fillColor="{background}" android:pathData="M8 0H24Q32 0 32 8V24Q32 32 24 32H8Q0 32 0 24V8Q0 0 8 0Z"/>
    <path android:fillColor="#00000000" android:strokeColor="{ink}" android:strokeWidth="1.85" android:strokeLineCap="round" android:strokeLineJoin="round" android:pathData="M10 6.5H18L23 11.5V24A1.5 1.5 0 0 1 21.5 25.5H10A1.5 1.5 0 0 1 8.5 24V8A1.5 1.5 0 0 1 10 6.5Z M18 6.5V12H23 M12 16H19 M12 20H19"/>
</vector>
'''


def apply(root):
    paths = {SHEET: patch_sheet((root / SHEET).read_text()), HOST: patch_host((root / HOST).read_text())}
    if len(STRINGS) != len(LABELS):
        raise ValueError('320 translation catalog count mismatch')
    for name, labels in zip(STRINGS, LABELS):
        paths[name] = patch_strings((root / name).read_text(), labels)
    # Mirror LocalizationTest's full string/plural key equality before compiling.
    catalogs = [{e.get('name') for e in ET.fromstring(paths[name])
                 if e.tag in ('string', 'plurals')} for name in STRINGS]
    for name, keys in zip(STRINGS, catalogs):
        if keys != catalogs[0]:
            raise ValueError('320 translation keys differ: ' + name + ' missing=' + str(sorted(catalogs[0] - keys)) + ' extra=' + str(sorted(keys - catalogs[0])))
    for name, colors in zip(BADGES, (('#E1CFFB', '#6032A0'), ('#53386D', '#ECD8FF'))):
        if (root / name).exists():
            raise ValueError('320 badge already exists')
        paths[name] = badge(*colors)
        ET.fromstring(paths[name])
    for name, data in paths.items():
        (root / name).write_text(data)
    print('OBHODUS_320_JOURNAL_SOURCE PASS', len(paths))


if __name__ == '__main__':
    if sys.flags.optimize:
        raise SystemExit('320 requires assertions')
    apply(Path(sys.argv[1]))
