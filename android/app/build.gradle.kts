import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.serialization)
}

// Dirección del servidor publicado. Se escribe en gradle.properties.
val urlApiRender = providers.gradleProperty("urlApiRender").getOrElse("").trim()

android {
    namespace = "predicont.espoch"
    compileSdk = 36

    defaultConfig {
        applicationId = "predicont.espoch"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        debug {
            // El servidor local. El teléfono lo alcanza con "adb reverse tcp:8000 tcp:8000".
            buildConfigField("String", "URL_API", "\"http://127.0.0.1:8000/\"")
        }
        release {
            buildConfigField("String", "URL_API", "\"$urlApiRender\"")
        }
    }

    buildFeatures {
        viewBinding = true
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
}

kotlin {
    compilerOptions {
        jvmTarget = JvmTarget.JVM_11
    }
}

// Sin la dirección de Render no se genera el APK final. Se revisa al empaquetar, y no al
// compilar, para que "gradlew test" funcione aunque todavía no exista esa dirección.
tasks.matching { it.name == "packageRelease" }.configureEach {
    val direccion = urlApiRender
    doFirst {
        if (!direccion.startsWith("https://") || !direccion.endsWith("/")) {
            throw GradleException(
                "Falta la dirección de Render. Escríbela en urlApiRender, en android/gradle.properties, " +
                    "con https:// al inicio y / al final.",
            )
        }
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.appcompat)
    implementation(libs.material)
    implementation(libs.androidx.constraintlayout)
    implementation(libs.androidx.activity.ktx)
    implementation(libs.androidx.fragment.ktx)
    implementation(libs.androidx.navigation.fragment.ktx)
    implementation(libs.androidx.navigation.ui)
    implementation(libs.androidx.lifecycle.viewmodel.ktx)
    implementation(libs.androidx.lifecycle.livedata.ktx)
    implementation(libs.androidx.viewpager2)

    implementation(libs.retrofit)
    implementation(libs.retrofit.serialization)
    implementation(libs.okhttp)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.kotlinx.coroutines.android)

    implementation(libs.mpandroidchart)

    testImplementation(libs.junit)
    testImplementation(libs.okhttp.mockwebserver)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.androidx.arch.core.testing)

    androidTestImplementation(libs.androidx.test.junit)
    androidTestImplementation(libs.androidx.test.runner)
}
