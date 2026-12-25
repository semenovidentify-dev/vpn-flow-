#!/usr/bin/env python3
"""Materialize optional UI slot against exact effective Obhodus 35.6.352.
No source in the checkout is changed by this script: it writes to a new dir.
The default-null slot is intentionally invisible until controller binding.
"""
import hashlib
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
EXPECTED = "56975876eaccef06d6291e181b4b5bd354f8a1ecb732e19b7a29ea606fa2fa3e"


def patch(source: str) -> str:
    def one(old: str, new: str) -> None:
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"source anchor count != 1: {old[:90]!r}")
        source = source.replace(old, new, 1)

    one(
        '    onSplitTunnelAppsSelected: (AndroidSplitTunnelList, Set<String>) -> Unit\n) {\n    val scope = rememberCoroutineScope()',
        '    onSplitTunnelAppsSelected: (AndroidSplitTunnelList, Set<String>) -> Unit,\n'
        '    youtubeSettings: YoutubeExperimentSettingsBinding353? = null\n'
        ') {\n    val scope = rememberCoroutineScope()',
    )
    one(
        '                        onSplitTunnelingClick = { route = AppSettingsRoute.SplitTunneling }\n                    )',
        '                        onSplitTunnelingClick = { route = AppSettingsRoute.SplitTunneling },\n'
        '                        youtubeSettings = youtubeSettings\n                    )',
    )
    one(
        '    onSplitTunnelingClick: () -> Unit\n) {\n    if (directSettings) {',
        '    onSplitTunnelingClick: () -> Unit,\n'
        '    youtubeSettings: YoutubeExperimentSettingsBinding353?\n'
        ') {\n    if (directSettings) {',
    )
    one(
        '                SmartConnectionSettingsRow334()\n            }\n            Spacer(Modifier.height(24.dp))\n            val shape = RoundedCornerShape(20.dp)',
        '                SmartConnectionSettingsRow334()\n            }\n'
        '            if (youtubeSettings != null) {\n'
        '                Spacer(Modifier.height(12.dp))\n'
        '                YoutubeExperimentSettingsCard353(youtubeSettings)\n'
        '            }\n'
        '            Spacer(Modifier.height(24.dp))\n            val shape = RoundedCornerShape(20.dp)',
    )
    one(
        '        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {\n            serverContent()\n            val systemVpnMode by OlcboxVpnState.systemVpnMode.collectAsStateWithLifecycle()',
        '        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {\n            serverContent()\n'
        '            youtubeSettings?.let { YoutubeExperimentSettingsCard353(it) }\n'
        '            val systemVpnMode by OlcboxVpnState.systemVpnMode.collectAsStateWithLifecycle()',
    )
    one(
        'private fun SmartConnectionSwitch334(checked: Boolean) {',
        'internal fun SmartConnectionSwitch334(checked: Boolean) {',
    )
    return source


def materialize(source: pathlib.Path, out: pathlib.Path) -> None:
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("effective AndroidAppSettingsSheets.kt differs from audited 35.6.352")
    if out.exists():
        raise ValueError("output must be a new directory")
    rendered = patch(raw.decode("utf-8"))
    out.mkdir(parents=True)
    (out / source.name).write_text(rendered, encoding="utf-8")
    for name in ("YoutubeExperimentUiState353.kt", "YoutubeExperimentSettingsCard353.kt"):
        shutil.copyfile(HERE / name, out / name)
    print("OPTIONAL YOUTUBE SETTINGS UI MATERIALIZED (NULL SLOT, NOT ACTIVE)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: prepare_youtube_settings.py <effective file> <new output dir>")
    materialize(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
