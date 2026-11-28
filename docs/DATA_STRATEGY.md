# What lives on the phone, and what comes from the server

The rule: anything that is the same for every parent and changes only with an app release ships **inside
the app**. Anything that is about this parent or decides what they may see is **owned by the server**. The
phone keeps a copy of the server's answers to make screens instant and to work offline, but it never
decides access or progress on its own.

## In the app (bundled, no network)

| Data | Where | Why |
|---|---|---|
| UI text in 9 languages, RTL rules | `i18n/Strings*.kt` | Same for everyone; changes with a release |
| Exercise animations, logo, themes | `ui/animation`, `ui/theme` | Code, not data |
| Age calculation preview (onboarding) | `domain/AgeCalculator.kt` | Instant feedback before an account exists. The server's age (`BabyOut.age`) is the one that counts |
| Demo-mode content | `data/mock/MockContent.kt` | Generated from the backend seed; only used when `API_BASE_URL = "mock"` |
| Install id, chosen language and theme, active baby | `TokenStore` (DataStore) | Device settings |

## From the server, cached on the phone

Stored as the server's JSON in SQLDelight (`cached_response`), keyed by baby, week and language.

| Screen | Shown from the phone while… | Otherwise |
|---|---|---|
| Today | saved today (local date) and less than **10 min** ago | asks the server |
| Roadmap | saved today and less than **15 min** ago | asks the server |
| Week detail | saved today and less than **30 min** ago | asks the server |

Any of these makes the copies stale at once: ticking an exercise or step, changing a milestone, editing the
baby, a purchase or restore (`syncSubscription`), unsent offline changes, or local midnight (the daily plan
and the week roll over). Offline, the last copy is always shown with the "saved on this phone" banner.
The rule is `data/repository/CachePolicy.kt` (tested in `CachePolicyTest`).

Why these screens: they are 95% of reads. A parent who switches tabs or goes back and forth costs the
server nothing. A parent who opens the app after the 09:00 push gets the server's fresh plan.

## Always from the server (never trusted from the phone)

| Data | Why |
|---|---|
| Sign-in, tokens | Security |
| Subscription and access (`has_premium`, `locked`) | Money. The server checks RevenueCat; the phone's store result only triggers `POST /me/subscription/sync` |
| Writes: completions, steps, milestones, baby edits | Source of truth. Sent at once, or queued in `pending_action` when offline and replayed in order |
| Notification preferences | The worker reads them to decide what to send |
| Push token registration | Sent once per token and language |

## On the server

| Data | Cached? |
|---|---|
| Curriculum (weeks 0–52, steps, exercises, milestones, translations) | In memory in every API process for 60 s (`content_cache.py`); admin edits clear it |
| Per-baby progress, milestone status, subscription, user | Never cached: read from Postgres on every request (indexed by `baby_id` / `user_id`) |
| Every GET response | `ETag` + `Cache-Control: private, no-cache`. Clients that send `If-None-Match` get `304` with no body |

## Next steps, when they are worth it

- **ETag on the phone.** The server already answers `304`. Storing the ETag next to each cached row needs a
  SQLDelight schema migration (a new column), so it was left out of this release. It would cut mobile data for
  revisits after the freshness window.
- **Content bundles.** If the curriculum grows a lot, serve it as a versioned, public, CDN-cached bundle per
  language (`GET /content/{version}/{lang}`) and keep only progress per baby. Today's responses are small enough
  that this isn't needed.
