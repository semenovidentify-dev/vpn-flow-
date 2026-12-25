package org.olcbox.app.ui.activities

fun main() {
    val initial = YoutubeExperimentUiState353()
    check(!initial.enabled)
    check(!initial.toggleEnabled) // no backend, no fake control
    check(!initial.updateEnabled)
    check(initial.visibleMode == YoutubeLocalModeUi353.Disabled)
    check(initial.validAppliedEpochMillis == null)
    check(YoutubeExperimentCopy353.updateHint(initial) != null)

    var states = 0
    for (enabled in listOf(false, true))
        for (canEnable in listOf(false, true))
            for (pending in listOf(false, true))
                for (wifi in listOf(false, true))
                    for (mode in YoutubeLocalModeUi353.entries)
                        for (strategy in YoutubeStrategyUpdateUi353.entries) {
                            val s = YoutubeExperimentUiState353(enabled, mode, pending, canEnable, wifi, strategy)
                            check(s.toggleEnabled == (!pending && (enabled || canEnable)))
                            check(s.updateEnabled == (enabled && !pending && wifi && !strategy.busy))
                            if (!enabled) check(s.visibleMode == YoutubeLocalModeUi353.Disabled)
                            if (s.updateEnabled) check(YoutubeExperimentCopy353.updateHint(s) != null)
                            // No false success: only a native state reports active, and never claims ads are blocked.
                            if (YoutubeExperimentCopy353.mode(s) == "Локальный режим активен") {
                                check(enabled && !pending && mode == YoutubeLocalModeUi353.LocalWifiActive)
                            }
                            if (strategy.busy) check(!s.updateEnabled)
                            if (enabled && !pending) check(s.toggleEnabled)
                            states++
                        }
    check(initial.copy(lastAppliedEpochMillis = 0).validAppliedEpochMillis == null)
    check(initial.copy(lastAppliedEpochMillis = Long.MAX_VALUE).validAppliedEpochMillis == null)
    check(initial.copy(lastAppliedEpochMillis = 1798200000000L).validAppliedEpochMillis == 1798200000000L)
    val stale = initial.copy(mode = YoutubeLocalModeUi353.LocalWifiActive)
    check(YoutubeExperimentCopy353.mode(stale) == "Выключено")
    check(YoutubeExperimentCopy353.strategy(initial.copy(strategyUpdate = YoutubeStrategyUpdateUi353.NoCompatible)).contains("Настройки сохранены"))
    check(YoutubeExperimentCopy353.strategy(initial.copy(strategyUpdate = YoutubeStrategyUpdateUi353.Applied)).contains("не подтверждено"))
    check(YoutubeExperimentCopy353.strategy(initial.copy(strategyUpdate = YoutubeStrategyUpdateUi353.Applied, lastAppliedEpochMillis = 1798200000000L)) == "Стратегия доступа к видео сохранена")
    check(!YoutubeExperimentCopy353.strategy(initial.copy(strategyUpdate = YoutubeStrategyUpdateUi353.StorageUnavailable)).contains("Настройки сохранены"))
    check(YoutubeExperimentCopy353.warning.contains("реальный IP"))
    check(YoutubeExperimentCopy353.warning.contains("VPN на роутере"))
    var actions = 0
    YoutubeExperimentSettingsBinding353(initial, { actions++ }, { actions++ })
    check(actions == 0) // binding creation is inert
    println("PASS: $states UI state combinations, default off, event-only control, honest fallback/status and date validation")
}
