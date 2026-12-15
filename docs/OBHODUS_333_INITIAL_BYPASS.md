# 333 — initial editable app exclusions

Owner explicitly approved automatic initial app exclusions, superseding the earlier proposal to ask for consent. Apply after the 332 and other 333 overlays:
`python3 ghostlane-ui/pixel3633/prepare_initial_bypass.py upstream`

Twelve exact package identifiers (Russia):
- MAX: `ru.oneme.app`
- VK: `com.vkontakte.android`
- Yandex Go: `ru.yandex.taxi`
- Fasten Russia: `ru.yandex.uber`
- Gosuslugi: `ru.rostel`
- Wildberries: `com.wildberries.ru`
- Ozon: `ru.ozon.app.android`
- T-Bank: `com.idamob.tinkoff.android`
- VTB: `ru.vtb24.mobilebanking.android`
- Avito: `com.avito.android`
- 2GIS: `ru.dublgis.dgismobile`
- Yandex Maps: `ru.yandex.yandexmaps`

Confirmed official Russia Fasten package is ru.yandex.uber (not the Kazakhstan com.fasten.rider variant). Removed SberBank from automatic whole-app exclusions on owner request; this does not add a force-tunnel domain override to existing Russia-direct rules. T-Bank retained; direct reachability during regional LTE restrictions varies and is not guaranteed by operator published lists. Avito, 2GIS and Yandex Maps selected as additional popular services listed by T2. No broad name/prefix match, no browsers, system components, Google services or VPN clients. Package visibility may prevent detection, in which case skip rather than guess. Check manifest queries before build; don't request a new broad permission solely for this feature.

On fresh installation with an empty VPN preferences store and equal first-install/update timestamps, seed only installed exact matches into ordinary saved bypassPackages and select BypassSelected if nonempty. If none are found, save AllApps. Updates and nonempty preferences preserve existing state, including deliberately empty selections. Concurrent initializers recheck inside DataStore transaction. No later automatic reinsertion; apps installed afterwards can be selected manually. Existing manual preset, toggles, settings hydration, and system VPN builder retained. Both UI manager and existing lazy service fallback use same initializer, covering early connect, quick tile, and system starts. No new timers, polling, per-packet overhead or native changes. Entire selected app bypasses tunnel regardless of domain mode; choosing AllApps restores normal per-destination rules. Android lockdown may block excluded traffic.

Before compilation test: clean install with 0/1/multiple matched packages; updated app with empty or saved prefs; removal of all checkmarks; manual additions; simultaneous initializer/edit; early start/quick tile/always-on; package visibility and missing/uninstalled packages; global vs Russia mode; device egress and actual CPU/battery impact. The new common Kotlin policy tests are now required by the 333 CI gate. The draft branch workflow is authorized to build a temporary ARM64 APK only after the effective source anchors and scope pass; native batch remains 332. No release publication. Real device/network and energy checks remain necessary.
