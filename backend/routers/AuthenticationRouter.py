from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import User, LoginSession, LoginThrottle
from backend.schemas.AuthenticationSchema import (
    LoginForm,
    OwnerRegister,
    PasswordChange,
)
from backend.services import AuthenticationService as service
from backend.services.SessionService import (
    check_origin,
    create_browser_session,
    revoke_browser_session,
    throttle,
    digest,
)
from backend.services.PlatformService import account_data
from backend.repositories.common import save_changes
from backend.security import verify_password, hash_password, create_token
from backend.config import production
from backend.time import now

router = APIRouter(prefix="/auth", tags=["Authentication"])


def client_key(request):
    # Do not trust arbitrary X-Forwarded-For values. Let the trusted reverse proxy
    # pass client addresses through Uvicorn's configured forwarded-allow-ips.
    return request.client.host if request.client else "unknown"


def attach_session(db, result, response):
    user = db.get(User, result["user"]["id"])
    create_browser_session(db, user, response)
    save_changes(db)
    return result


@router.post("/register-owner", status_code=201)
def register(
    form: OwnerRegister,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    check_origin(request)
    throttle(db, "register:" + client_key(request), maximum=20, window_minutes=60)
    return attach_session(db, service.register_owner(db, form), response)


def sign_in(form, request, response, db, admin_only=False):
    check_origin(request)
    throttle(db, "login-ip:" + client_key(request), maximum=100)
    identity_key = "login:" + client_key(request) + ":" + str(form.email).lower()
    throttle(db, identity_key, maximum=10)
    result = service.login(db, form)
    user = db.get(User, result["user"]["id"])
    if admin_only and user.role != "platform_admin":
        raise HTTPException(401, "Email or password is incorrect for this portal.")
    if not admin_only and user.role == "platform_admin":
        raise HTTPException(
            403, "Use the separate platform administrator sign-in page."
        )
    if not admin_only and form.role and user.role != form.role:
        raise HTTPException(401, "Email or password is incorrect for this portal.")
    row = db.get(LoginThrottle, digest(identity_key))
    if row:
        row.attempts = 0
    return attach_session(db, result, response)


@router.post("/login")
def login(
    form: LoginForm, request: Request, response: Response, db: Session = Depends(get_db)
):
    return sign_in(form, request, response, db)


@router.post("/admin/login")
def admin_login(
    form: LoginForm, request: Request, response: Response, db: Session = Depends(get_db)
):
    return sign_in(form, request, response, db, admin_only=True)


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return account_data(db, user)


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    revoke_browser_session(db, request, response)
    save_changes(db)
    return {"message": "Signed out."}


@router.post("/change-password")
def change_password(
    form: PasswordChange,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(form.current_password, user.password_hash):
        raise HTTPException(400, "Your current password is incorrect.")
    user.password_hash = hash_password(form.password)
    user.token_version += 1
    db.query(LoginSession).filter(
        LoginSession.user_id == user.id, LoginSession.revoked_at.is_(None)
    ).update({LoginSession.revoked_at: now()})
    create_browser_session(db, user, response)
    save_changes(db)
    return {
        "access_token": create_token(user),
        "token_type": "bearer",
        "user": account_data(db, user),
    }
