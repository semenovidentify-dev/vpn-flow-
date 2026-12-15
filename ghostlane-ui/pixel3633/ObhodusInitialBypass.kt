package org.olcbox.app.vpn

// Exact store package identifiers, no broad prefix or label matching.
internal val ObhodusInitialBypassPackages = setOf(
    "ru.oneme.app", // MAX
    "com.vkontakte.android", // VK
    "ru.yandex.taxi", // Yandex Go
    "ru.yandex.uber", // Fasten Russia
    "ru.rostel", // Gosuslugi
    "com.wildberries.ru", // Wildberries
    "ru.ozon.app.android", // Ozon
    "com.idamob.tinkoff.android", // T-Bank
    "ru.vtb24.mobilebanking.android", // VTB
    "com.avito.android", // Avito
    "ru.dublgis.dgismobile", // 2GIS
    "ru.yandex.yandexmaps", // Yandex Maps
)

internal fun initialBypassPackages(
    freshInstall: Boolean,
    emptyPreferences: Boolean,
    installed: Set<String>
): Set<String> = if (freshInstall && emptyPreferences)
    ObhodusInitialBypassPackages.intersect(installed) else emptySet()
