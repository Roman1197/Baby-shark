package com.babyshark.app.ads

import kotlinx.coroutines.delay

/** What happened when the parent was shown a rewarded ad. */
sealed interface AdResult {
    /** Watched to the end: the content may open. */
    data object Rewarded : AdResult
    /** Closed early: nothing opens. */
    data object Dismissed : AdResult
    /** No ad could be loaded (offline, none available, or no ads on this platform). */
    data object Unavailable : AdResult
}

/**
 * Rewarded ads that open free content: an activity in weeks 0–10, or a whole week in weeks 11–25.
 * Each opening needs its own ad (the rules are in backend/app/domain/access.py).
 */
interface RewardedAds {
    suspend fun show(): AdResult
}

/** No ad network on this platform: free parents can still subscribe. */
object NoAds : RewardedAds {
    override suspend fun show(): AdResult = AdResult.Unavailable
}

/** Stands in for an ad where there is no ad network (tests, previews): a short pause, then the reward. */
object PretendAds : RewardedAds {
    override suspend fun show(): AdResult {
        delay(800)
        return AdResult.Rewarded
    }
}
