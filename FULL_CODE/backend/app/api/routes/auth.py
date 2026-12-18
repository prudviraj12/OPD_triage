"""Staff sign-in, current account and sign-out."""

from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select

from ...core.security import COOKIE, DUMMY_HASH, PASSWORDS, serializer
from ...models import User
from ...schemas import Login
from ...services.patients.visits import audit
from ..dependencies import Account, Db


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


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
