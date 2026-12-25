package org.olcbox.app.ui.activities

/**
 * Rendering-only snapshot of the existing controller. The controller owns
 * persistence, actual VPN ownership, network generations and update jobs.
 * Never infer that advertisements were removed from a network/session state.
 */
internal enum class YoutubeLocalModeUi353 {
    Disabled, WaitingForWifi, Starting, LocalWifiActive, StandardVpn,
    Held, NeedsConsent, Unavailable
}

internal enum class YoutubeStrategyUpdateUi353 {
    NotUpdated, Fetching, Testing, Applied, UpToDate, NoCompatible,
    FailedRetained, CancelledRetained, StorageUnavailable, RolledBack;

    val busy: Boolean get() = this == Fetching || this == Testing
}

internal data class YoutubeExperimentUiState353(
    /** Requested preference, not the claim that a native connection exists. */
    val enabled: Boolean = false,
    val mode: YoutubeLocalModeUi353 = YoutubeLocalModeUi353.Disabled,
    val togglePending: Boolean = false,
    /** Set only after the integrated service can safely honor enable. */
    val canEnable: Boolean = false,
    /**
     * Only true when controller can start an explicit, bounded Wi-Fi test:
     * validated physical Wi-Fi, valid generation, consent and ready service.
     */
    val canUpdateOnCurrentNetwork: Boolean = false,
    val strategyUpdate: YoutubeStrategyUpdateUi353 = YoutubeStrategyUpdateUi353.NotUpdated,
    /** Actual last successfully persisted/selected strategy; not a fetch timestamp. */
    val lastAppliedEpochMillis: Long? = null,
) {
    // A user retains the ability to turn off a preference even while an
    // update is running or a required network condition disappears.
    val toggleEnabled: Boolean get() = !togglePending && (enabled || canEnable)
    val updateEnabled: Boolean get() = enabled && !togglePending &&
        canUpdateOnCurrentNetwork && !strategyUpdate.busy

    // A stale active callback cannot draw an active state for a disabled option.
    val visibleMode: YoutubeLocalModeUi353 get() = when {
        !enabled -> YoutubeLocalModeUi353.Disabled
        togglePending -> YoutubeLocalModeUi353.Starting
        else -> if (mode == YoutubeLocalModeUi353.Disabled) YoutubeLocalModeUi353.Unavailable else mode
    }

    /** Do not show an unverified/missing or nonsensical applied date. */
    val validAppliedEpochMillis: Long? get() =
        lastAppliedEpochMillis?.takeIf { it in 1L..253402300799999L }
}

/** Only instantiate when service integration is available. Null at the
 * sheet's call site draws no experiment UI and invokes no callbacks. */
internal data class YoutubeExperimentSettingsBinding353(
    val state: YoutubeExperimentUiState353,
    val onEnabledChange: (Boolean) -> Unit,
    val onUpdateStrategies: () -> Unit,
)

internal object YoutubeExperimentCopy353 {
    const val title = "YouTube без рекламы"
    const val subtitle = "Эксперимент · только по Wi-Fi"
    const val warning = "YouTube может видеть ваш реальный IP. Результат зависит от региона и провайдера; VPN на роутере может сохранить зарубежный IP."
    const val update = "Обновить стратегии"

    fun mode(state: YoutubeExperimentUiState353): String = when {
        state.togglePending -> "Применяем настройку…"
        else -> when (state.visibleMode) {
            YoutubeLocalModeUi353.Disabled -> "Выключено"
            YoutubeLocalModeUi353.WaitingForWifi -> "Ожидание Wi-Fi"
            YoutubeLocalModeUi353.Starting -> "Подключаем локальный режим…"
            YoutubeLocalModeUi353.LocalWifiActive -> "Локальный режим активен"
            YoutubeLocalModeUi353.StandardVpn -> "Используется обычный VPN"
            YoutubeLocalModeUi353.Held -> "Ожидание безопасного подключения"
            YoutubeLocalModeUi353.NeedsConsent -> "Требуется разрешение VPN"
            YoutubeLocalModeUi353.Unavailable -> "Локальный режим недоступен"
        }
    }

    fun strategy(state: YoutubeExperimentUiState353): String = when (state.strategyUpdate) {
        YoutubeStrategyUpdateUi353.NotUpdated -> "Стратегии ещё не обновлялись"
        YoutubeStrategyUpdateUi353.Fetching -> "Загружаем стратегии…"
        YoutubeStrategyUpdateUi353.Testing -> "Проверяем стратегии по Wi-Fi…"
        YoutubeStrategyUpdateUi353.Applied -> if (state.validAppliedEpochMillis != null)
            "Стратегия доступа к видео сохранена" else "Сохранение стратегии не подтверждено"
        YoutubeStrategyUpdateUi353.UpToDate -> "Стратегии актуальны"
        YoutubeStrategyUpdateUi353.NoCompatible -> "Нет совместимых стратегий. Настройки сохранены."
        YoutubeStrategyUpdateUi353.FailedRetained -> "Не удалось обновить. Настройки сохранены."
        YoutubeStrategyUpdateUi353.CancelledRetained -> "Проверка отменена. Настройки сохранены."
        YoutubeStrategyUpdateUi353.StorageUnavailable -> "Не удалось подтвердить сохранение стратегии"
        YoutubeStrategyUpdateUi353.RolledBack -> if (state.validAppliedEpochMillis != null)
            "Возвращена предыдущая рабочая стратегия" else "Используется встроенная стратегия"
    }

    fun updateHint(state: YoutubeExperimentUiState353): String? = when {
        state.strategyUpdate.busy || state.togglePending -> null
        !state.enabled -> "Включите функцию для обновления"
        !state.canUpdateOnCurrentNetwork -> "Обновление доступно при подходящем Wi-Fi"
        else -> "Для проверки откроется YouTube. Запустите видео."
    }
}
