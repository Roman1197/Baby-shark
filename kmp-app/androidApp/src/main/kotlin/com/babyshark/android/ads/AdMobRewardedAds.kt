package com.babyshark.android.ads

import android.app.Activity
import android.app.Application
import com.babyshark.android.billing.CurrentActivity
import com.babyshark.app.ads.AdResult
import com.babyshark.app.ads.RewardedAds
import com.google.android.gms.ads.AdError
import com.google.android.gms.ads.AdRequest
import com.google.android.gms.ads.FullScreenContentCallback
import com.google.android.gms.ads.LoadAdError
import com.google.android.gms.ads.MobileAds
import com.google.android.gms.ads.rewarded.RewardedAd
import com.google.android.gms.ads.rewarded.RewardedAdLoadCallback
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.coroutines.resume

/**
 * Google AdMob rewarded ads. The ad unit comes from the build (-PadmobRewardedUnitId); the default is Google's
 * public test unit, which always serves a test ad and earns nothing. See docs/MONETIZATION.md.
 */
class AdMobRewardedAds(private val app: Application, private val unitId: String) : RewardedAds {
    private var initialized = false

    override suspend fun show(): AdResult = withContext(Dispatchers.Main) {
        if (!initialized) {
            MobileAds.initialize(app) {}
            initialized = true
        }
        val activity = CurrentActivity.get() ?: return@withContext AdResult.Unavailable
        val ad = withTimeoutOrNull(LOAD_TIMEOUT_MS) { load(activity) } ?: return@withContext AdResult.Unavailable
        present(activity, ad)
    }

    private suspend fun load(activity: Activity): RewardedAd? = suspendCancellableCoroutine { c ->
        RewardedAd.load(activity, unitId, AdRequest.Builder().build(), object : RewardedAdLoadCallback() {
            override fun onAdLoaded(ad: RewardedAd) { if (c.isActive) c.resume(ad) }
            override fun onAdFailedToLoad(error: LoadAdError) { if (c.isActive) c.resume(null) }
        })
    }

    private suspend fun present(activity: Activity, ad: RewardedAd): AdResult = suspendCancellableCoroutine { c ->
        var earned = false
        ad.fullScreenContentCallback = object : FullScreenContentCallback() {
            override fun onAdDismissedFullScreenContent() {
                if (c.isActive) c.resume(if (earned) AdResult.Rewarded else AdResult.Dismissed)
            }
            override fun onAdFailedToShowFullScreenContent(error: AdError) {
                if (c.isActive) c.resume(AdResult.Unavailable)
            }
        }
        ad.show(activity) { earned = true }
    }

    private companion object {
        const val LOAD_TIMEOUT_MS = 15_000L
    }
}
