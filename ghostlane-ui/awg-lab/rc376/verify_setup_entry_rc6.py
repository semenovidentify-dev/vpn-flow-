#!/usr/bin/env python3
"""Verify the actual restored Android direct Connections entry point and two
explicit existing profile options. No alternate permission/key action."""
from pathlib import Path
import sys
a=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
p=a/'AndroidMainScreen.kt';s=p.read_text()
i=s.index('val routes362=rememberHomeRoutes362')
callback=s[i:s.index('CompositionLocalProvider(',i)]
assert 'appSettingsInitialRoute = AppSettingsInitialRoute.Hub' in callback and 'openConnections365 = true' in callback and 'settleSettings(true)' in callback,callback
assert 'VpnService.prepare' not in callback and 'onPasteFromClipboard' not in callback
i=s.index('private fun ObhodusSettingsServers(');section=s[i:]
assert 'title = "Подключения"' in section and 'Ключ подключения LTE' in section and 'AwgSettingsCardLab(' in section
assert 'rememberSaveable { mutableStateOf(openInitially) }' in section or 'if (openInitially)' in section
assert 'Ключ подключения Wi-Fi' in (a/'AwgSettingsCardLab.kt').read_text()
print('RC6_REAL_DIRECT_CONNECTIONS_BOTH_EXPLICIT_CHOICES_SOURCE_GATE_PASS')
