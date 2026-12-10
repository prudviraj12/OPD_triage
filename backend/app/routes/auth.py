from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..schemas import Login
from ..services.visits import audit

COOKIE = "opd_session"
PASSWORDS = PasswordHasher()
DUMMY_HASH = PASSWORDS.hash("unregistered staff member")
router = APIRouter(prefix="/api/auth", tags=["Authentication"])
Db = Annotated[Session, Depends(get_db)]


def serializer(request: Request):
    return URLSafeTimedSerializer(request.app.state.settings.secret, salt="opd-staff-session")


def current_user(request: Request, db: Db) -> User:
    cookie = request.cookies.get(COOKIE)
    if cookie:
        try:
            user_id = serializer(request).loads(cookie, max_age=request.app.state.settings.cookie_hours * 3600)
            user = db.get(User, user_id)
            if user is not None and user.active and user.role in {"nurse", "observer", "management"}:
                return user
        except BadSignature:
            pass
    raise HTTPException(401, "Sign in with a staff account.")


Account = Annotated[User, Depends(current_user)]


def clinical_staff(user: Account) -> User:
    if user.role not in {"nurse", "observer"}:
        raise HTTPException(403, "Clinical staff access is required.")
    return user


Staff = Annotated[User, Depends(clinical_staff)]


def nurse_only(user: Staff) -> User:
    if user.role != "nurse":
        raise HTTPException(403, "A nurse account is required to change patient records.")
    return user


Nurse = Annotated[User, Depends(nurse_only)]


def staff_info(user: User) -> dict:
    return {"username": user.username, "name": user.display_name, "role": user.role}


@router.post("/login")
def login(data: Login, request: Request, response: Response, db: Db):
    user = db.scalar(select(User).where(User.username == data.username.casefold()))
    try:
        PASSWORDS.verify(user.password_hash if user else DUMMY_HASH, data.password)
    except (InvalidHashError, VerificationError):
        raise HTTPException(401, "The username or password is incorrect.") from None
    if user is None or not user.active or user.role not in {"nurse", "observer", "management"}:
        raise HTTPException(401, "The username or password is incorrect.")
    settings = request.app.state.settings
    response.set_cookie(
        COOKIE, serializer(request).dumps(user.id), max_age=settings.cookie_hours * 3600,
        httponly=True, secure=settings.secure_cookie, samesite="lax",
    )
    audit(db, user.id, "signed_in")
    db.commit()
    return staff_info(user)


@router.get("/me")
def me(user: Account):
    return staff_info(user)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response):
    response.delete_cookie(COOKIE, httponly=True, secure=request.app.state.settings.secure_cookie, samesite="lax")
