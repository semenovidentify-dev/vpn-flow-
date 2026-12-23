plugins { id("com.android.library"); id("org.jetbrains.kotlin.android"); id("org.jetbrains.kotlin.plugin.compose") }
android {
    namespace = "media.semenov.flow.kit"
    compileSdk = 36
    defaultConfig { minSdk = 30;  }
    buildFeatures { compose = true }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
kotlin { jvmToolchain(17) }
dependencies { api(platform("androidx.compose:compose-bom:2025.09.00")); api("androidx.compose.material3:material3") }
