import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

// İmza anahtarı depoda durmaz: imza.properties yalnız yayını hazırlayan yerde bulunur.
val imza = Properties().apply {
    val d = rootProject.file("imza.properties")
    if (d.exists()) d.inputStream().use { load(it) }
}

// Sürüm, bilgisayardaki panelle aynıdır
val surum = Regex("^SURUM = \"([^\"]+)\"", RegexOption.MULTILINE)
    .find(rootProject.file("../src/balik_botu_nobeti.py").readText())!!.groupValues[1]
val sayilar = surum.split(".").map { it.toInt() } + listOf(0, 0)

android {
    namespace = "com.theburzzz.alfa2panel"
    compileSdk = 35
    buildToolsVersion = "35.0.0"
    defaultConfig {
        applicationId = "com.theburzzz.alfa2panel"
        minSdk = 26
        targetSdk = 35
        versionCode = sayilar[0] * 10000 + sayilar[1] * 100 + sayilar[2]
        versionName = surum
    }
    signingConfigs {
        create("yayin") {
            if (imza.getProperty("dosya") != null) {
                storeFile = file(imza.getProperty("dosya"))
                storePassword = imza.getProperty("sifre")
                keyAlias = imza.getProperty("ad")
                keyPassword = imza.getProperty("sifre")
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
            signingConfig = signingConfigs.getByName(if (imza.getProperty("dosya") != null) "yayin" else "debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    lint { disable += "InvalidFragmentVersionForActivityResult" }      // Fragment kullanılmıyor, Google kitaplığından geliyor
    buildFeatures {
        compose = true
        buildConfig = true
    }
    testOptions {
        unitTests {
            isIncludeAndroidResources = true
            all { t -> System.getenv("ROBOLECTRIC")?.let { t.systemProperty("robolectric.offline", "true"); t.systemProperty("robolectric.dependency.dir", it) } }
        }
    }
    packaging { resources.excludes += "/META-INF/{AL2.0,LGPL2.1}" }
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2024.12.01"))
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    // Eşleştirme karesini okumak için Google'ın okuyucusu; kamera izni gerekmez
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.14.1")
    testImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}
