plugins { id("com.android.application") }
android {
    namespace = "media.semenov.vaultfixture"
    compileSdk = 36
    defaultConfig {
        applicationId = "media.semenov.vaultfixture"
        minSdk = 30
        targetSdk = 34
        versionCode = 1
        versionName = "1"
    }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
}
