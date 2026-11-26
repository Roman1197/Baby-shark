package com.babyshark.app.data.local

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import okio.Path.Companion.toPath

fun createDataStore(path: String): DataStore<Preferences> =
    PreferenceDataStoreFactory.createWithPath(produceFile = { path.toPath() })

/** Small key-value settings: auth tokens and the selected baby. */
class TokenStore(private val store: DataStore<Preferences>) {
    private val access = stringPreferencesKey("access_token")
    private val refresh = stringPreferencesKey("refresh_token")
    private val babyId = longPreferencesKey("baby_id")

    val activeBabyId: Flow<Long?> = store.data.map { it[babyId] }

    suspend fun accessToken(): String? = store.data.first()[access]
    suspend fun refreshToken(): String? = store.data.first()[refresh]
    suspend fun babyId(): Long? = store.data.first()[babyId]

    suspend fun saveTokens(accessToken: String, refreshToken: String) {
        store.edit { it[access] = accessToken; it[refresh] = refreshToken }
    }

    suspend fun saveBabyId(id: Long) {
        store.edit { it[babyId] = id }
    }

    suspend fun clear() {
        store.edit { it.clear() }
    }
}
