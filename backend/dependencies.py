# Backend/dependencies.py (Multi-Tenancy & Stale Workspace Safeguards)
from fastapi import Depends, HTTPException, Request
from Backend.models import User


def gym_context(request: Request, user: User = Depends(get_current_user)):
    """Validate gym scoping and check for stale browser tab branch mismatches."""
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
