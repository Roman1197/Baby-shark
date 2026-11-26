plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.compose.compiler)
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
        versionCode = providers.gradleProperty("versionCode").orNull?.toIntOrNull() ?: 1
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
}
