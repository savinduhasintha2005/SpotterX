"""Revocable server-side browser sessions with HttpOnly cookies and CSRF."""

from datetime import timedelta, timezone
import hashlib
import hmac
import secrets
from fastapi import HTTPException
from backend.config import (
    allowed_origins,
    production,
    session_cookie_name,
    csrf_cookie_name,
)
from backend.models import LoginSession, LoginThrottle, User
from backend.time import now

SESSION_HOURS = 8
IDLE_MINUTES = 60


def aware(value):
    return (
        value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    ).astimezone(timezone.utc)


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def check_origin(request):
    origin = request.headers.get("origin")

    print("\n========== ORIGIN DEBUG ==========")
    print("Browser Origin:", repr(origin))
    print("Allowed Origins:", repr(allowed_origins()))
    print("==================================\n")

    if origin and origin.rstrip("/") not in allowed_origins():
        raise HTTPException(
            status_code=403,
            detail="This browser origin is not allowed.",
        )

    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(
            status_code=403,
            detail="Cross-site account requests are not allowed.",
        )


def create_browser_session(db, user, response):
    secret = secrets.token_urlsafe(48)
    csrf = secrets.token_urlsafe(32)
    expires = now() + timedelta(hours=SESSION_HOURS)
    session = LoginSession(
        user_id=user.id,
        token_hash=digest(secret),
        csrf_hash=digest(csrf),
        token_version=user.token_version,
        expires_at=expires,
    )
    db.add(session)
    db.flush()
    response.set_cookie(
        session_cookie_name(),
        session.id + "." + secret,
        httponly=True,
        secure=production(),
        samesite="strict",
        path="/",
        max_age=SESSION_HOURS * 3600,
    )
    response.set_cookie(
        csrf_cookie_name(),
        csrf,
        httponly=False,
        secure=production(),
        samesite="strict",
        path="/",
        max_age=SESSION_HOURS * 3600,
    )
    return session


def read_browser_session(db, request):
    cookie = request.cookies.get(session_cookie_name(), "")
    if "." not in cookie:
        raise HTTPException(401, "Please sign in again.")
    session_id, secret = cookie.split(".", 1)
    record = (
        db.query(LoginSession, User)
        .join(User, User.id == LoginSession.user_id)
        .filter(LoginSession.id == session_id)
        .first()
    )
    session = record[0] if record else None
    if (
        session is None
        or session.revoked_at
        or not hmac.compare_digest(session.token_hash, digest(secret))
        or aware(session.expires_at) <= now()
        or aware(session.last_seen_at) < now() - timedelta(minutes=IDLE_MINUTES)
    ):
        raise HTTPException(401, "Your session has expired. Please sign in again.")
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        check_origin(request)
        csrf = request.headers.get("X-XSRF-TOKEN", "")
        cookie_csrf = request.cookies.get(csrf_cookie_name(), "")
        if (
            not csrf
            or not hmac.compare_digest(csrf, cookie_csrf)
            or not hmac.compare_digest(session.csrf_hash, digest(csrf))
        ):
            raise HTTPException(
                403, "The security token is missing. Refresh the page and try again."
            )
    if aware(session.last_seen_at) < now() - timedelta(minutes=1):
        session.last_seen_at = now()
        db.commit()
    return session, record[1]


def revoke_browser_session(db, request, response):
    cookie = request.cookies.get(session_cookie_name(), "")
    if "." in cookie:
        session = db.get(LoginSession, cookie.split(".", 1)[0])
        if session and hmac.compare_digest(
            session.token_hash, digest(cookie.split(".", 1)[1])
        ):
            session.revoked_at = now()
    response.delete_cookie(
        session_cookie_name(),
        path="/",
        secure=production(),
        httponly=True,
        samesite="strict",
    )
    response.delete_cookie(
        csrf_cookie_name(), path="/", secure=production(), samesite="strict"
    )


def throttle(db, key, maximum=10, window_minutes=15):
    from sqlalchemy.exc import IntegrityError

    key = digest(key)
    row = (
        db.query(LoginThrottle)
        .filter(LoginThrottle.key == key)
        .with_for_update()
        .first()
    )
    if row is None:
        row = LoginThrottle(key=key, window_start=now(), attempts=0)
        db.add(row)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            row = (
                db.query(LoginThrottle)
                .filter(LoginThrottle.key == key)
                .with_for_update()
                .one()
            )
    if aware(row.window_start) < now() - timedelta(minutes=window_minutes):
        row.window_start = now()
        row.attempts = 0
    if row.attempts >= maximum:
        db.rollback()
        raise HTTPException(
            429,
            "Too many attempts. Please try again later.",
            headers={"Retry-After": str(window_minutes * 60)},
        )
    row.attempts += 1
    # Commit before credential verification so failed attempts also persist.
    db.commit()
