plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.compose.compiler)
}

// Firebase (push notifications and Crashlytics crash reports) is configured by google-services.json from your
// Firebase project. Without the file the app still builds and runs; push and crash reports are simply off.
if (file("google-services.json").exists()) {
    apply(plugin = "com.google.gms.google-services")
    apply(plugin = "com.google.firebase.crashlytics")
}

android {
    namespace = "com.babyshark.android"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.babyshark.android"
        minSdk = 26
        targetSdk = 35
        versionName = "0.1.0"
        // Override with -PapiBaseUrl=https://api.example.com (CI sets it for phone builds).
        // Default 10.0.2.2 = host machine from the Android emulator.
        val apiBaseUrl = providers.gradleProperty("apiBaseUrl").orNull?.takeIf { it.isNotBlank() } ?: "http://10.0.2.2:8000"
        buildConfigField("String", "API_BASE_URL", "\"$apiBaseUrl\"")
        // RevenueCat public Google Play SDK key (starts with "goog_"). -PrevenuecatAndroidKey=… or env
        // REVENUECAT_ANDROID_API_KEY. Empty = no real store: demo builds use the on-device mock instead.
        val rcKey = providers.gradleProperty("revenuecatAndroidKey").orNull
            ?: providers.environmentVariable("REVENUECAT_ANDROID_API_KEY").orNull ?: ""
        buildConfigField("String", "REVENUECAT_ANDROID_KEY", "\"$rcKey\"")
        versionCode = providers.gradleProperty("versionCode").orNull?.toIntOrNull() ?: 1
    }
    // One fixed debug key for every build (local and CI), so a newer APK installs over an older one.
    // Debug-only and intentionally public; release builds must use a private key from CI secrets.
    signingConfigs {
        getByName("debug") {
            storeFile = file("debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation(project(":shared"))
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)
    implementation(libs.firebase.crashlytics)
    implementation(libs.revenuecat.purchases)
}
