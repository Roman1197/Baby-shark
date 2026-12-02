package com.babyshark.app.data.local

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import okio.Path.Companion.toPath

fun createDataStore(path: String): DataStore<Preferences> =
    PreferenceDataStoreFactory.createWithPath(produceFile = { path.toPath() })

/** Small key-value settings: auth tokens, the selected baby and the theme. */
class TokenStore(private val store: DataStore<Preferences>) {
    private val access = stringPreferencesKey("access_token")
    private val refresh = stringPreferencesKey("refresh_token")
    private val babyId = longPreferencesKey("baby_id")
    private val theme = stringPreferencesKey("theme")
    private val language = stringPreferencesKey("language")
    private val installId = stringPreferencesKey("install_id")
    private val biometricLock = booleanPreferencesKey("biometric_lock")

    /** Random id for this app install (sent as device_id with the push token). Kept across sign-out. */
    suspend fun installId(): String {
        store.data.first()[installId]?.let { return it }
        val id = (1..32).map { "0123456789abcdef"[kotlin.random.Random.nextInt(16)] }.joinToString("")
        store.edit { it[installId] = id }
        return id
    }

    /** Chosen app language code, or null to follow the phone's language. Kept across sign-out. */
    val languageCode: Flow<String?> = store.data.map { it[language] }

    suspend fun saveLanguage(code: String?) {
        store.edit { if (code == null) it.remove(language) else it[language] = code }
    }

    /** Selected app theme name (see ui/theme/AppTheme). Kept across sign-out. */
    val themeName: Flow<String?> = store.data.map { it[theme] }

    suspend fun saveTheme(name: String) {
        store.edit { it[theme] = name }
    }

    /** Ask for fingerprint or face when the app opens. Belongs to the signed-in parent, so sign-out turns it off. */
    val biometricLockOn: Flow<Boolean> = store.data.map { it[biometricLock] == true }

    suspend fun saveBiometricLock(on: Boolean) {
        store.edit { it[biometricLock] = on }
    }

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

    /** Sign-out: forget the account and baby, keep device preferences such as the theme. */
    suspend fun clear() {
        store.edit { it.remove(access); it.remove(refresh); it.remove(babyId); it.remove(biometricLock) }
    }
}
