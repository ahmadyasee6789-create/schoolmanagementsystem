from sqlalchemy import Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import relationship

from app.db.base import Base


class StudentWithdrawal(Base):
    __tablename__ = "student_withdrawals"
    __table_args__ = (
        Index("uq_withdrawal_active_enrollment", "enrollment_id", unique=True,
              postgresql_where=text("status = 'withdrawn'"), sqlite_where=text("status = 'withdrawn'")),
        ForeignKeyConstraint(["student_id", "organization_id"], ["students.id", "students.organization_id"], name="fk_withdrawal_student_org", ondelete="RESTRICT"),
        ForeignKeyConstraint(["enrollment_id", "student_id"], ["student_enrollments.id", "student_enrollments.student_id"], name="fk_withdrawal_enrollment_student", ondelete="RESTRICT"),
        CheckConstraint("status IN ('withdrawn', 'reversed')", name="ck_withdrawal_status"),
    )

    id = Column(Integer, primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True)
    student_id = Column(Integer, nullable=False)
    enrollment_id = Column(Integer, nullable=False)
    withdrawal_date = Column(Date, nullable=False)
    last_attendance_date = Column(Date, nullable=True)
    reason = Column(String(100), nullable=False)
    destination_school = Column(String(255), nullable=True)
    remarks = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="withdrawn", server_default="withdrawn")
    approved_by = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    approved_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    reversed_by = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    reversed_at = Column(DateTime(timezone=True), nullable=True)
    reversal_reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    student = relationship("Student")
    enrollment = relationship("StudentEnrollment", overlaps="student")
    clearance = relationship("StudentWithdrawalClearance", back_populates="withdrawal", uselist=False, cascade="all, delete-orphan")
    events = relationship("StudentWithdrawalAudit", back_populates="withdrawal", order_by="StudentWithdrawalAudit.created_at")


class StudentWithdrawalClearance(Base):
    __tablename__ = "student_withdrawal_clearances"
    __table_args__ = (UniqueConstraint("withdrawal_id", name="uq_withdrawal_clearance"),)
    id = Column(Integer, primary_key=True)
    withdrawal_id = Column(Integer, ForeignKey("student_withdrawals.id", ondelete="CASCADE"), nullable=False)
    fee_cleared = Column(Boolean, nullable=False, default=False, server_default="false")
    library_cleared = Column(Boolean, nullable=False, default=False, server_default="false")
    documents_cleared = Column(Boolean, nullable=False, default=False, server_default="false")
    administrative_remarks = Column(Text, nullable=True)
    checked_by = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    checked_at = Column(DateTime(timezone=True), nullable=True)
    withdrawal = relationship("StudentWithdrawal", back_populates="clearance")


class StudentWithdrawalAudit(Base):
    __tablename__ = "student_withdrawal_audit"
    id = Column(Integer, primary_key=True)
    withdrawal_id = Column(Integer, ForeignKey("student_withdrawals.id", ondelete="RESTRICT"), nullable=False, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    action = Column(String(40), nullable=False)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    withdrawal = relationship("StudentWithdrawal", back_populates="events")
