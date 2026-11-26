package com.babyshark.app

import android.content.Context
import app.cash.sqldelight.db.SqlDriver
import app.cash.sqldelight.driver.android.AndroidSqliteDriver
import com.babyshark.app.cache.BabySharkDb
import io.ktor.client.HttpClient
import io.ktor.client.engine.okhttp.OkHttp

class AndroidDeps(private val context: Context, override val apiBaseUrl: String) : PlatformDeps {
    override fun sqlDriver(): SqlDriver = AndroidSqliteDriver(BabySharkDb.Schema, context, "babyshark.db")
    override fun dataStorePath(): String = context.filesDir.resolve("babyshark.preferences_pb").absolutePath
    override fun httpClient(): HttpClient = HttpClient(OkHttp)
}
