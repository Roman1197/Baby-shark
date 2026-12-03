"""RevenueCat customer record -> subscription state (pure)."""

from datetime import datetime, timezone

from app.domain.subscription import state_from_subscriber

NOW = datetime(2026, 11, 27, 12, tzinfo=timezone.utc)


def _body(expires="2026-12-04T12:00:00Z", period="normal", unsub=None, grace=None, ent="premium"):
    return {"subscriber": {
        "entitlements": {ent: {"expires_date": expires, "grace_period_expires_date": grace,
                               "product_identifier": "babyshark_premium:annual"}},
        "subscriptions": {"babyshark_premium:annual": {"period_type": period, "unsubscribe_detected_at": unsub,
                                                       "expires_date": expires, "store": "play_store"}},
    }}


def test_states():
    assert state_from_subscriber(_body(period="trial"), "premium", NOW).status == "trial"
    s = state_from_subscriber(_body(), "premium", NOW)
    assert s.status == "active" and s.product_id == "babyshark_premium:annual"
    assert s.expires_at == datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
    assert state_from_subscriber(_body(unsub="2026-11-26T10:00:00Z"), "premium", NOW).status == "cancelled"
    assert state_from_subscriber(_body(expires="2026-11-20T00:00:00Z"), "premium", NOW).status == "expired"
    # Billing-retry grace period keeps access.
    g = state_from_subscriber(_body(expires="2026-11-20T00:00:00Z", grace="2026-12-01T00:00:00Z"), "premium", NOW)
    assert g.status == "active"
    # Lifetime purchase: no expiry.
    assert state_from_subscriber(_body(expires=None), "premium", NOW).expires_at is None


def test_no_entitlement():
    assert state_from_subscriber(_body(ent="other"), "premium", NOW) is None
    assert state_from_subscriber({"subscriber": {}}, "premium", NOW) is None
    assert state_from_subscriber({}, "premium", NOW) is None


def test_admin_grants_never_replace_a_live_store_subscription():
    from app.domain.subscription import admin_grant_allowed, keeps_state_without_store_record

    assert admin_grant_allowed(None, False)
    assert admin_grant_allowed("admin", True)  # extend a grant
    assert admin_grant_allowed("revenuecat", False)  # a lapsed purchase
    assert not admin_grant_allowed("revenuecat", True)
    assert keeps_state_without_store_record("admin") and not keeps_state_without_store_record("revenuecat")
