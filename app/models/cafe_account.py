from datetime import datetime

from sqlalchemy import String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CafeAccount(Base):
    __tablename__ = "cafe_accounts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    cafe_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    cafe_url: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    writer_id: Mapped[str | None] = mapped_column(String(100), nullable=True, default=None)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
