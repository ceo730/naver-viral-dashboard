from datetime import date, datetime

from sqlalchemy import Date, DateTime, Boolean, Integer, String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class MonitoringResult(Base):
    __tablename__ = "monitoring_results"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    exposure_mapping_id: Mapped[int] = mapped_column(
        ForeignKey("exposure_mappings.id", ondelete="CASCADE")
    )
    check_date: Mapped[date] = mapped_column(Date, nullable=False)

    # 1차 필터: Naver API 결과
    api_found: Mapped[bool] = mapped_column(Boolean, default=False)
    api_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # 2차 검증: 브라우저 자동화 결과
    browser_found: Mapped[bool] = mapped_column(Boolean, default=False)
    browser_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # 최종 상태
    status: Mapped[str] = mapped_column(String(20), default="not_exposed")  # exposed / not_exposed
    previous_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status_changed: Mapped[bool] = mapped_column(Boolean, default=False)
    rank_change: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    exposure_mapping = relationship("ExposureMapping", back_populates="monitoring_results")
