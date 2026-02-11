from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ExposureMapping(Base):
    __tablename__ = "exposure_mappings"
    __table_args__ = (
        UniqueConstraint(
            "product_id", "keyword_id", "account_type", "account_id",
            name="uq_mapping",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    keyword_id: Mapped[int] = mapped_column(ForeignKey("keywords.id", ondelete="CASCADE"))
    account_type: Mapped[str] = mapped_column(String(10), nullable=False)  # "blog" or "cafe"
    account_id: Mapped[int] = mapped_column(nullable=False)  # BlogAccount.id or CafeAccount.id
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    product = relationship("Product", back_populates="exposure_mappings")
    keyword = relationship("Keyword", back_populates="exposure_mappings")
    monitoring_results = relationship(
        "MonitoringResult", back_populates="exposure_mapping", cascade="all, delete-orphan"
    )
