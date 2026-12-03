"""Admin statistics beyond content, and managing parents' accounts (search, detail, free premium, delete)."""

from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from app.fs import FsSession

from app.domain.access import has_premium
from app.domain.age import AgeInputError, compute_infant_age
from app.domain.care import CARE_KINDS
from app.domain.subscription import ADMIN_PROVIDER, admin_grant_allowed
from app.models import (
    Baby,
    BabyExerciseCompletion,
    CareLog,
    DevicePushToken,
    SubscriptionState,
    User,
)
from app.schemas.admin import (
    AdminParentBaby,
    AdminParentDetail,
    AdminParentListItem,
    AdminParentPage,
    DayCount,
    LabelCount,
)
from app.services import account_service
from app.services.baby_service import today_utc

SIGNUP_DAYS = 30


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _premium(st: SubscriptionState | None, now: datetime) -> bool:
    """Premium right now: the same rule as app.domain.access.has_premium (a cancelled plan runs to its end)."""
    return st is not None and st.status in ("trial", "active", "cancelled") and (
        st.expires_at is None or st.expires_at > now)


def _ranked(counter: Counter) -> list[LabelCount]:
    return [LabelCount(label=k, count=c) for k, c in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))]


# shortcut: these statistics read every parent and subscription row (Firestore has no GROUP BY). Fine for tens of
# thousands of parents; past that, keep running totals in a stats document that the worker updates.
async def extra_metrics(session: FsSession) -> dict:
    """The statistics fields added to AdminMetrics."""
    now = _now()
    week_ago, month_ago = now - timedelta(days=7), now - timedelta(days=30)
    parents, subs = await asyncio.gather(session.find(User, role="parent"), session.find(SubscriptionState))

    first_day = today_utc() - timedelta(days=SIGNUP_DAYS - 1)
    by_day = Counter(u.created_at.date() for u in parents if u.created_at and u.created_at.date() >= first_day)
    signups = [DayCount(date=first_day + timedelta(days=i), count=by_day.get(first_day + timedelta(days=i), 0))
               for i in range(SIGNUP_DAYS)]
    kinds = Counter({k: await session.count(CareLog, kind=k) for k in CARE_KINDS})

    return dict(
        signups_by_day=signups,
        active_parents_7d=sum(1 for u in parents if u.last_active_at and u.last_active_at >= week_ago),
        active_parents_30d=sum(1 for u in parents if u.last_active_at and u.last_active_at >= month_ago),
        premium_parents=sum(1 for st in subs if _premium(st, now)),
        subscriptions_by_status=[LabelCount(label=s, count=c) for s, c in sorted(Counter(st.status for st in subs).items())],
        admin_grants=sum(1 for st in subs if st.provider == ADMIN_PROVIDER and _premium(st, now)),
        google_parents=sum(1 for u in parents if u.google_sub is not None),
        password_parents=sum(1 for u in parents if (u.password_hash or "").startswith("scrypt$")),
        languages=_ranked(Counter(u.locale or "unknown" for u in parents)),
        care_logs_total=await session.count(CareLog),
        care_logs_7d=await session.count(CareLog, ("created_at", ">=", week_ago)),
        care_logs_by_kind=[x for x in _ranked(kinds) if x.count],
        completed_exercises_7d=await session.count(BabyExerciseCompletion, ("completed_at", ">=", week_ago)),
        premature_babies=await session.count(Baby, is_premature=True),
    )


# ---------------------------------------------------------------- parents
async def list_parents(session: FsSession, q: str, offset: int, limit: int) -> AdminParentPage:
    now = _now()
    needle = q.strip().lower()
    # shortcut: searches in memory (Firestore has no substring search); fine for tens of thousands of parents.
    parents = [u for u in await session.find(User, role="parent") if needle in (u.email or "")]
    parents.sort(key=lambda u: (u.created_at, u.id), reverse=True)
    page = parents[offset:offset + limit]
    ids = [u.id for u in page]
    subs: dict[int, SubscriptionState] = {}
    counts: Counter = Counter()
    for i in range(0, len(ids), 30):  # Firestore 'in' takes at most 30 values
        chunk = ids[i:i + 30]
        subs |= {st.user_id: st for st in await session.find(SubscriptionState, ("user_id", "in", chunk))}
        counts.update(b.user_id for b in await session.find(Baby, ("user_id", "in", chunk)))
    items = [AdminParentListItem(
        id=u.id, email=u.email, created_at=u.created_at, last_active_at=u.last_active_at, locale=u.locale,
        babies=counts[u.id], subscription_status=subs[u.id].status if u.id in subs else "none",
        has_premium=_premium(subs.get(u.id), now), google=u.google_sub is not None,
    ) for u in page]
    return AdminParentPage(total=len(parents), items=items)


async def _user(session: FsSession, user_id: int) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Parent not found")
    return user


async def parent_detail(session: FsSession, user_id: int) -> AdminParentDetail:
    user = await _user(session, user_id)
    st = await session.first(SubscriptionState, user_id=user.id)
    babies = sorted(await session.find(Baby, user_id=user.id), key=lambda b: b.id)
    out_babies = []
    for b in babies:
        try:
            week: int | None = compute_infant_age(
                birth_date=b.birth_date, today=today_utc(), is_premature=b.is_premature,
                expected_due_date=b.expected_due_date, gestational_weeks_at_birth=b.gestational_weeks_at_birth,
            ).active_week
        except AgeInputError:
            week = None
        out_babies.append(AdminParentBaby(
            id=b.id, name=b.name, birth_date=b.birth_date, is_premature=b.is_premature, active_week=week,
            exercises_done=await session.count(BabyExerciseCompletion, baby_id=b.id),
            care_logs=await session.count(CareLog, baby_id=b.id),
        ))
    status_ = st.status if st else "none"
    return AdminParentDetail(
        id=user.id, email=user.email, role=user.role, created_at=user.created_at, last_active_at=user.last_active_at,
        locale=user.locale, google=user.google_sub is not None, has_password=user.password_hash.startswith("scrypt$"),
        devices=await session.count(DevicePushToken, user_id=user.id, is_active=True),
        babies=out_babies, subscription_status=status_, subscription_provider=st.provider if st else None,
        product_id=st.product_id if st else None, expires_at=st.expires_at if st else None,
        has_premium=has_premium("active" if status_ == "cancelled" else status_, st.expires_at if st else None),
    )


async def grant_premium(session: FsSession, user_id: int, days: int) -> AdminParentDetail:
    """Free premium for testers or support, for ``days`` from now. A live store subscription is left alone."""
    user = await _user(session, user_id)
    st = await session.first(SubscriptionState, user_id=user.id)
    live = st is not None and has_premium("active" if st.status == "cancelled" else st.status, st.expires_at)
    if not admin_grant_allowed(st.provider if st else None, live):
        raise HTTPException(status.HTTP_409_CONFLICT, "This parent has a store subscription; it can't be replaced here")
    if st is None:
        st = SubscriptionState(user_id=user.id)
        session.add(st)
    st.provider, st.product_id, st.status = ADMIN_PROVIDER, "admin_grant", "active"
    st.expires_at = _now() + timedelta(days=days)
    await session.commit()
    return await parent_detail(session, user_id)


async def revoke_premium(session: FsSession, user_id: int) -> AdminParentDetail:
    """End premium an admin gave. Store subscriptions are cancelled in the store, not here."""
    user = await _user(session, user_id)
    st = await session.first(SubscriptionState, user_id=user.id)
    if st is None or st.provider != ADMIN_PROVIDER:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only premium given by an admin can be ended here")
    st.status, st.expires_at = "expired", _now()
    await session.commit()
    return await parent_detail(session, user_id)


async def delete_parent(session: FsSession, user_id: int, admin_id: int) -> None:
    """Delete a parent's account and all its data (every table cascades), e.g. on a deletion request by e-mail."""
    user = await _user(session, user_id)
    if user.id == admin_id or user.role != "parent":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only parent accounts can be deleted here")
    await account_service.delete_user(session, user.id)
