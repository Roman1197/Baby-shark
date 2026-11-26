package com.babyshark.android

import android.app.Application
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.babyshark.app.AndroidDeps
import com.babyshark.app.App
import com.babyshark.app.AppGraph

class BabySharkApplication : Application() {
    val graph: AppGraph by lazy { AppGraph(AndroidDeps(this, BuildConfig.API_BASE_URL)) }
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val graph = (application as BabySharkApplication).graph
        setContent { App(graph) }
    }
}
