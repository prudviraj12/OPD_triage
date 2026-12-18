"""Password hashing (Argon2) and the signed staff-session cookie."""

from argon2 import PasswordHasher
from fastapi import Request
from itsdangerous import URLSafeTimedSerializer


COOKIE = "opd_session"


PASSWORDS = PasswordHasher()


DUMMY_HASH = PASSWORDS.hash("unregistered staff member")


def serializer(request: Request):
    return URLSafeTimedSerializer(request.app.state.settings.secret, salt="opd-staff-session")
