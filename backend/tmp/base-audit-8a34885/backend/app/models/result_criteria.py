from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ResultCriteria(Base):
    __tablename__ = "result_criteria"
    __table_args__ = (
        UniqueConstraint("tenant_id", name="uq_result_criteria_tenant"),
        CheckConstraint("pass_percentage >= 0 AND pass_percentage <= 100", name="ck_result_criteria_pass_pct"),
        CheckConstraint("promotion_percentage IS NULL OR (promotion_percentage >= 0 AND promotion_percentage <= 100)", name="ck_result_criteria_promotion_pct"),
        CheckConstraint("allowed_failed_subjects >= 0", name="ck_result_criteria_failed_subjects"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    pass_percentage: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False, default=50)
    promotion_percentage: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True, default=50)
    allowed_failed_subjects: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    require_compulsory_subjects_pass: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
