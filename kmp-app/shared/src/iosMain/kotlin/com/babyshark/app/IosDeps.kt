package com.babyshark.app

import androidx.compose.ui.window.ComposeUIViewController
import app.cash.sqldelight.db.SqlDriver
import app.cash.sqldelight.driver.native.NativeSqliteDriver
import com.babyshark.app.billing.BillingService
import com.babyshark.app.billing.BridgedBillingService
import com.babyshark.app.billing.StoreBridge
import com.babyshark.app.cache.BabySharkDb
import io.ktor.client.HttpClient
import io.ktor.client.engine.darwin.Darwin
import kotlinx.cinterop.ExperimentalForeignApi
import platform.Foundation.NSDocumentDirectory
import platform.Foundation.NSFileManager
import platform.Foundation.NSURL
import platform.Foundation.NSUserDomainMask
import platform.UIKit.UIViewController

class IosDeps(override val apiBaseUrl: String, private val storeBridge: StoreBridge? = null) : PlatformDeps {
    /** App Store billing via the Swift RevenueCat bridge when one is passed in. */
    override fun billing(): BillingService = storeBridge?.let(::BridgedBillingService) ?: super.billing()

    override fun sqlDriver(): SqlDriver = NativeSqliteDriver(BabySharkDb.Schema, "babyshark.db")

    @OptIn(ExperimentalForeignApi::class)
    override fun dataStorePath(): String {
        val dir: NSURL? = NSFileManager.defaultManager.URLForDirectory(
            directory = NSDocumentDirectory, inDomain = NSUserDomainMask,
            appropriateForURL = null, create = false, error = null,
        )
        return requireNotNull(dir).path + "/babyshark.preferences_pb"
    }

    override fun httpClient(): HttpClient = HttpClient(Darwin)
}

private var graph: AppGraph? = null

/**
 * Called from Swift:
 * `MainViewControllerKt.MainViewController(apiBaseUrl: "http://localhost:8000", storeBridge: RevenueCatStoreBridge())`.
 * Pass `nil` as storeBridge to run without the App Store (development).
 */
fun MainViewController(apiBaseUrl: String, storeBridge: StoreBridge?): UIViewController {
    val g = graph ?: AppGraph(IosDeps(apiBaseUrl, storeBridge)).also { graph = it }
    return ComposeUIViewController { App(g) }
}
