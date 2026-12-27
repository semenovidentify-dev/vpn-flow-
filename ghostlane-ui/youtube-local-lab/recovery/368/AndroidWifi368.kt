package org.olcbox.app.vpn

import android.net.NetworkCapabilities

internal fun NetworkCapabilities.youtubeEligible368(): Boolean = youtubeWifi368(
    wifi = hasTransport(NetworkCapabilities.TRANSPORT_WIFI),
    cellular = hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR),
    vpn = hasTransport(NetworkCapabilities.TRANSPORT_VPN),
    physical = hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN),
    internet = hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET),
    validated = hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED),
    captive = hasCapability(NetworkCapabilities.NET_CAPABILITY_CAPTIVE_PORTAL)
)
