package org.olcbox.app.ui.features.home

/** Only a known-empty persisted inventory and known-absent Wi-Fi profile
 * qualify for generic onboarding. A migrated, partial, refused or not-yet-read
 * inventory is not mistaken for a clean install. Ownership always wins. */
internal enum class SetupPresentation376 { Existing, Checking, ConfigureVpn }
internal enum class SetupTap376 { ExistingAction, OpenConnections, Ignore }

internal fun emptyLocationInventory376(hasLocations:Boolean,hasRefused:Boolean,
                                       selectionWithdrawn:Boolean,hasSelection:Boolean):Boolean =
    !hasLocations&&!hasRefused&&!selectionWithdrawn&&!hasSelection

internal fun setupPresentation376(choice:AdaptiveChoice369,wifiReady:Boolean?,
                                  emptyLocationInventory:Boolean?,lteReady:Boolean=false):SetupPresentation376 {
    if(choice.active || choice.failed ||
        (choice.action!=AdaptiveAction369.Configure && choice.action!=AdaptiveAction369.NoNetwork))
        return SetupPresentation376.Existing
    if(wifiReady==true || lteReady || emptyLocationInventory==false)return SetupPresentation376.Existing
    if(wifiReady==false && emptyLocationInventory==true)return SetupPresentation376.ConfigureVpn
    return SetupPresentation376.Checking
}

internal fun setupTap376(mode:SetupPresentation376,blocked:Boolean):SetupTap376=when {
    blocked -> SetupTap376.Ignore
    mode==SetupPresentation376.Checking -> SetupTap376.Ignore
    mode==SetupPresentation376.ConfigureVpn -> SetupTap376.OpenConnections
    else -> SetupTap376.ExistingAction
}
