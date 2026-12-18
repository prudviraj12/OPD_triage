"""Staff sign-in request."""

from typing import Annotated

from pydantic import StringConstraints

from .common import InputModel


class Login(InputModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]
