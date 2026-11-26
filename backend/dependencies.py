# Backend/dependencies.py (Multi-Tenancy & Stale Workspace Safeguards)
from fastapi import Depends, HTTPException, Request
from Backend.models import User


def gym_context(request: Request, user: User = Depends(get_current_user)):
    """Validate gym scoping and check for stale browser tab branch mismatches."""
"""Shared login, role and member-access checks for protected endpoints."""

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from Backend.database import get_db
from Backend.models import User, MemberProfile
from Backend.security import JWT_SECRET, JWT_ALGORITHM
from Backend.repositories.UserRepository import find_by_id

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    error = HTTPException(
        401, "Please sign in again.", headers={"WWW-Authenticate": "Bearer"}
    )
    if credentials is None:
        from Backend.services.SessionService import read_browser_session

        session, user = read_browser_session(db, request)
        if (
            user is None
            or not user.is_active
            or session.token_version != user.token_version
        ):
            raise error
        return user
    try:
        payload = jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "exp", "ver"]},
        )
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError):
        raise error from None
    user = find_by_id(db, user_id)
    if user is None or not user.is_active or payload["ver"] != user.token_version:
        raise error
    return user


def gym_context(request: Request, user: User = Depends(get_current_user)):
    if user.role == "platform_admin":
        raise HTTPException(403, "Use the platform administration portal.")
    if user.gym_id is None:
        raise HTTPException(403, "Set up your gym first.")

    # Stale workspace safeguard: detect if browser tab is operating on an out-of-sync branch
    selected_gym = request.headers.get("X-SpotterX-Gym")
    if user.role == "owner" and selected_gym and selected_gym != str(user.gym_id):
        raise HTTPException(
            409,
            {
                "code": "branch_changed",
                "message": (
                    "Your selected branch changed in another session. Choose a"
                    " branch to continue."
                ),
                "message": "Your selected branch changed in another session. Choose a branch to continue.",
            },
        )
    return user


def owner_context(user: User = Depends(gym_context)):
    """Enforce that the caller is an owner."""
    if user.role != "owner":
        raise HTTPException(403, "Only the gym owner can do this.")
    return user


def owner(user: User = Depends(gym_user)):
    """Enforce owner privileges with an active gym subscription."""
    if user.role != "owner":
        raise HTTPException(403, "Only the gym owner can do this.")
    return user
def platform_admin(user: User = Depends(get_current_user)):
    if user.role != "platform_admin" or user.gym_id is not None:
        raise HTTPException(403, "Only a platform administrator can do this.")
    return user


def gym_user(user: User = Depends(gym_context), db: Session = Depends(get_db)):
    from Backend.models import GymSubscription
    from Backend.services.PlatformService import has_access

    subscription = (
        db.query(GymSubscription).filter(GymSubscription.gym_id == user.gym_id).first()
    )
    if not has_access(subscription):
        raise HTTPException(
            403,
            {
                "code": "subscription_required",
                "message": "Your gym subscription needs attention. The gym owner can review its status in Platform subscription.",
            },
        )
    return user


def owner(user: User = Depends(gym_user)):
    if user.role != "owner":
        raise HTTPException(403, "Only the gym owner can do this.")
    return user


def staff(user: User = Depends(gym_user)):
    if user.role not in ("owner", "coach"):
        raise HTTPException(403, "Only an owner or coach can do this.")
    return user


def coach(user: User = Depends(gym_user)):
    if user.role != "coach":
        raise HTTPException(403, "Only a coach can do this.")
    return user


def member(user: User = Depends(gym_user)):
    if user.role != "member":
        raise HTTPException(403, "Only a member can do this.")
    return user


def accessible_member(db, actor, member_id):
    if actor.role not in ("owner", "coach", "member"):
        raise HTTPException(
            403,
            "Platform administration does not grant access to member health records.",
        )
    account = (
        db.query(User)
        .filter(
            User.id == member_id, User.role == "member", User.gym_id == actor.gym_id
        )
        .first()
    )
    profile = db.get(MemberProfile, member_id)
    if account is None or profile is None:
        raise HTTPException(404, "Member not found.")
    if actor.role == "member" and actor.id != member_id:
        raise HTTPException(404, "Member not found.")
    if actor.role == "coach" and (
        profile.coach_id != actor.id or not account.is_active
    ):
        raise HTTPException(404, "Member not found.")
    return account, profile
