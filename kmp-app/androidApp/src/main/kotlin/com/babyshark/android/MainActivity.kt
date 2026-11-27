package com.babyshark.android

import android.Manifest
import android.app.Application
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import com.babyshark.android.push.PushChannels
import com.babyshark.app.AndroidDeps
import com.babyshark.app.App
import com.babyshark.app.AppGraph
import com.babyshark.app.push.PushNavigationCoordinator
import com.babyshark.app.push.PushTokens
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging

class BabySharkApplication : Application() {
    val graph: AppGraph by lazy { AppGraph(AndroidDeps(this, BuildConfig.API_BASE_URL)) }

    override fun onCreate() {
        super.onCreate()
        PushChannels.create(this)
        // Firebase is configured only when the build had a google-services.json; otherwise push stays off.
        if (FirebaseApp.getApps(this).isNotEmpty()) {
            FirebaseMessaging.getInstance().token.addOnSuccessListener { PushTokens.onNewToken(it, "android") }
        }
    }
}

class MainActivity : ComponentActivity() {
    private val askNotifications = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        // Cold start from a notification tap: the payload is in the launch intent's extras.
        if (savedInstanceState == null) forwardNotification(intent)
        val graph = (application as BabySharkApplication).graph
        setContent { App(graph, onSignedInWithBaby = ::requestNotificationPermission) }
    }

    // Warm start (singleTop): the app was already open.
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        forwardNotification(intent)
    }

    private fun forwardNotification(intent: Intent?) {
        val extras = intent?.extras ?: return
        val data = extras.keySet().mapNotNull { k -> extras.getString(k)?.let { k to it } }.toMap()
        PushNavigationCoordinator.onNotificationClicked(data)
    }

    /** Android 13+ needs runtime permission to show notifications. Asked once the parent is in the app. */
    private fun requestNotificationPermission() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return
        if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return
        askNotifications.launch(Manifest.permission.POST_NOTIFICATIONS)
    }
}
