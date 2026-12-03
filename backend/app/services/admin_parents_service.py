"""Admin statistics beyond content, and managing parents' accounts (search, detail, free premium, delete)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import Date, and_, case, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.access import has_premium
from app.domain.age import AgeInputError, compute_infant_age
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


def _premium_sql(now: datetime):
    """SQL for "premium right now", the same rule as app.domain.access.has_premium (a cancelled plan runs to its end)."""
    return and_(
        SubscriptionState.status.in_(("trial", "active", "cancelled")),
        or_(SubscriptionState.expires_at.is_(None), SubscriptionState.expires_at > now),
    )


async def _count(session: AsyncSession, stmt) -> int:
    return int(await session.scalar(stmt) or 0)


async def extra_metrics(session: AsyncSession) -> dict:
    """The statistics fields added to AdminMetrics."""
    now = _now()
    week_ago, month_ago = now - timedelta(days=7), now - timedelta(days=30)
    parents = User.role == "parent"

    first_day = today_utc() - timedelta(days=SIGNUP_DAYS - 1)
    day = cast(User.created_at, Date)
    rows = await session.execute(
        select(day, func.count()).where(parents, User.created_at >= datetime.combine(first_day, datetime.min.time(), timezone.utc))
        .group_by(day)
    )
    by_day = {d: c for d, c in rows.all()}
    signups = [DayCount(date=first_day + timedelta(days=i), count=by_day.get(first_day + timedelta(days=i), 0))
               for i in range(SIGNUP_DAYS)]

    statuses = await session.execute(select(SubscriptionState.status, func.count()).group_by(SubscriptionState.status))
    languages = await session.execute(
        select(func.coalesce(User.locale, "unknown"), func.count()).where(parents).group_by(User.locale)
        .order_by(func.count().desc())
    )
    kinds = await session.execute(select(CareLog.kind, func.count()).group_by(CareLog.kind).order_by(func.count().desc()))

    return dict(
        signups_by_day=signups,
        active_parents_7d=await _count(session, select(func.count()).where(parents, User.last_active_at >= week_ago)),
        active_parents_30d=await _count(session, select(func.count()).where(parents, User.last_active_at >= month_ago)),
        premium_parents=await _count(session, select(func.count()).select_from(SubscriptionState).where(_premium_sql(now))),
        subscriptions_by_status=[LabelCount(label=s, count=c) for s, c in statuses.all()],
        admin_grants=await _count(session, select(func.count()).select_from(SubscriptionState).where(
            SubscriptionState.provider == ADMIN_PROVIDER, _premium_sql(now))),
        google_parents=await _count(session, select(func.count()).where(parents, User.google_sub.is_not(None))),
        password_parents=await _count(session, select(func.count()).where(parents, User.password_hash.like("scrypt$%"))),
        languages=[LabelCount(label=loc, count=c) for loc, c in languages.all()],
        care_logs_total=await _count(session, select(func.count()).select_from(CareLog)),
        care_logs_7d=await _count(session, select(func.count()).select_from(CareLog).where(CareLog.created_at >= week_ago)),
        care_logs_by_kind=[LabelCount(label=k, count=c) for k, c in kinds.all()],
        completed_exercises_7d=await _count(session, select(func.count()).select_from(BabyExerciseCompletion).where(
            BabyExerciseCompletion.completed_at >= week_ago)),
        premature_babies=await _count(session, select(func.count()).select_from(Baby).where(Baby.is_premature.is_(True))),
    )


# ---------------------------------------------------------------- parents
async def list_parents(session: AsyncSession, q: str, offset: int, limit: int) -> AdminParentPage:
    now = _now()
    where = [User.role == "parent"]
    if q.strip():
        where.append(User.email.ilike(f"%{q.strip().lower()}%"))
    total = await _count(session, select(func.count()).select_from(User).where(*where))
    babies = select(func.count()).select_from(Baby).where(Baby.user_id == User.id).scalar_subquery()
    rows = await session.execute(
        select(User, babies, SubscriptionState.status,
               case((_premium_sql(now), True), else_=False))
        .outerjoin(SubscriptionState, SubscriptionState.user_id == User.id)
        .where(*where)
        .order_by(User.created_at.desc(), User.id.desc())
        .offset(offset).limit(limit)
    )
    items = [AdminParentListItem(
        id=u.id, email=u.email, created_at=u.created_at, last_active_at=u.last_active_at, locale=u.locale,
        babies=n or 0, subscription_status=st or "none", has_premium=bool(prem), google=u.google_sub is not None,
    ) for u, n, st, prem in rows.all()]
    return AdminParentPage(total=total, items=items)


async def _user(session: AsyncSession, user_id: int) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Parent not found")
    return user


async def parent_detail(session: AsyncSession, user_id: int) -> AdminParentDetail:
    user = await _user(session, user_id)
    st = await session.scalar(select(SubscriptionState).where(SubscriptionState.user_id == user.id))
    babies = (await session.scalars(select(Baby).where(Baby.user_id == user.id).order_by(Baby.id))).all()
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
            exercises_done=await _count(session, select(func.count()).select_from(BabyExerciseCompletion).where(
                BabyExerciseCompletion.baby_id == b.id)),
            care_logs=await _count(session, select(func.count()).select_from(CareLog).where(CareLog.baby_id == b.id)),
        ))
    status_ = st.status if st else "none"
    return AdminParentDetail(
        id=user.id, email=user.email, role=user.role, created_at=user.created_at, last_active_at=user.last_active_at,
        locale=user.locale, google=user.google_sub is not None, has_password=user.password_hash.startswith("scrypt$"),
        devices=await _count(session, select(func.count()).select_from(DevicePushToken).where(
            DevicePushToken.user_id == user.id, DevicePushToken.is_active.is_(True))),
        babies=out_babies, subscription_status=status_, subscription_provider=st.provider if st else None,
        product_id=st.product_id if st else None, expires_at=st.expires_at if st else None,
        has_premium=has_premium("active" if status_ == "cancelled" else status_, st.expires_at if st else None),
    )


async def grant_premium(session: AsyncSession, user_id: int, days: int) -> AdminParentDetail:
    """Free premium for testers or support, for ``days`` from now. A live store subscription is left alone."""
    user = await _user(session, user_id)
    st = await session.scalar(select(SubscriptionState).where(SubscriptionState.user_id == user.id))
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


async def revoke_premium(session: AsyncSession, user_id: int) -> AdminParentDetail:
    """End premium an admin gave. Store subscriptions are cancelled in the store, not here."""
    user = await _user(session, user_id)
    st = await session.scalar(select(SubscriptionState).where(SubscriptionState.user_id == user.id))
    if st is None or st.provider != ADMIN_PROVIDER:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only premium given by an admin can be ended here")
    st.status, st.expires_at = "expired", _now()
    await session.commit()
    return await parent_detail(session, user_id)


async def delete_parent(session: AsyncSession, user_id: int, admin_id: int) -> None:
    """Delete a parent's account and all its data (every table cascades), e.g. on a deletion request by e-mail."""
    user = await _user(session, user_id)
    if user.id == admin_id or user.role != "parent":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only parent accounts can be deleted here")
    await account_service.delete_user(session, user.id)
