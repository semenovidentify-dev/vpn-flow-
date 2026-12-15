# 333 — initial editable app exclusions

Owner explicitly approved automatic initial app exclusions, superseding the earlier proposal to ask for consent. Apply after the 332 and other 333 overlays:
`python3 ghostlane-ui/pixel3633/prepare_initial_bypass.py upstream`

Six exact package identifiers checked against store listings:
- MAX https://www.rustore.ru/catalog/app/ru.oneme.app
- VK https://play.google.com/store/apps/details?id=com.vkontakte.android
- Yandex Go https://play.google.com/store/apps/details?id=ru.yandex.taxi
- SberBank https://www.rustore.ru/catalog/app/ru.sberbankmobile
- T-Bank https://www.rustore.ru/catalog/app/com.idamob.tinkoff.android
- VTB https://www.rustore.ru/catalog/app/ru.vtb24.mobilebanking.android

"Fast" is ambiguous; no guessed package. No broad name/prefix match, no browsers, system components, Google services or VPN clients. Package visibility may prevent detection, in which case skip rather than guess. Check manifest queries before build; don't request a new broad permission solely for this feature.

On fresh installation with an empty VPN preferences store and equal first-install/update timestamps, seed only installed exact matches into ordinary saved bypassPackages and select BypassSelected if nonempty. If none are found, save AllApps. Updates and nonempty preferences preserve existing state, including deliberately empty selections. Concurrent initializers recheck inside DataStore transaction. No later automatic reinsertion; apps installed afterwards can be selected manually. Existing manual preset, toggles, settings hydration, and system VPN builder retained. Both UI manager and existing lazy service fallback use same initializer, covering early connect, quick tile, and system starts. No new timers, polling, per-packet overhead or native changes. Entire selected app bypasses tunnel regardless of domain mode; choosing AllApps restores normal per-destination rules. Android lockdown may block excluded traffic.

Before compilation test: clean install with 0/1/multiple matched packages; updated app with empty or saved prefs; removal of all checkmarks; manual additions; simultaneous initializer/edit; early start/quick tile/always-on; package visibility and missing/uninstalled packages; global vs Russia mode; device egress and actual CPU/battery impact. No effective-tree execution or Kotlin tests in this session. No build dispatch or version request changes.
