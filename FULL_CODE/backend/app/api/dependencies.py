"""Request dependencies: database session and role-based access (staff, clinical staff, nurse)."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from itsdangerous import BadSignature
from sqlalchemy.orm import Session

from ..core.security import COOKIE, serializer
from ..database import get_db
from ..models import User


Db = Annotated[Session, Depends(get_db)]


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
