package com.babyshark.app.push

/** Screens a push notification (or any deep link) can open. */
sealed interface AppRoute {
    data object Today : AppRoute
    data object Roadmap : AppRoute
    data class WeekDetail(val babyId: String, val weekNumber: Int) : AppRoute
}
