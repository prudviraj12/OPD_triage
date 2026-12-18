"""Department catalogue, including retired historical names."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from ..database.base import Base


class Department(Base):
    __tablename__ = "departments"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
