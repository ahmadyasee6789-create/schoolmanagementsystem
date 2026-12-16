from datetime import datetime
from sqlalchemy import (
    String, Integer, DateTime, ForeignKey, Date, Numeric, Column, UniqueConstraint, Text
)
from sqlalchemy.orm import relationship
from app.db.base import Base

class SalaryPayment(Base):
    __tablename__ = "salary_payments"

    id = Column(Integer, primary_key=True, index=True)

    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)


    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)

    salary_id = Column(Integer, ForeignKey("staff_salaries.id"), nullable=True)
    session_id = Column(Integer, ForeignKey("academic_sessions.id"), nullable=False)

    month = Column(Integer, nullable=False)
    year = Column(Integer, nullable=False)

    gross_amount = Column(Numeric(10, 2), nullable=False)
    deductions = Column(Numeric(10, 2), default=0)
    bonus = Column(Numeric(10, 2), default=0)
    net_amount = Column(Numeric(10, 2), nullable=False)

    paid_date = Column(Date, nullable=True)
    payment_method = Column(String, nullable=True)
    status = Column(String, default="pending")

    created_at = Column(DateTime, default=datetime.utcnow)

    payment_reference = Column(String(100), nullable=True)
    payment_notes = Column(String(2000), nullable=True)
    recorded_by = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True)
    recorded_at = Column(DateTime(timezone=True), nullable=True)
    __table_args__ = (UniqueConstraint("organization_id", "employee_id", "session_id", "month", "year", name="uq_payroll_employee_period"),)

    # relationships
    employee = relationship("Employee")
    salary = relationship("StaffSalary")
    session = relationship("AcademicSession", back_populates="salary_payments")

class PayrollAudit(Base):
    __tablename__ = "payroll_audit"
    id = Column(Integer, primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    payment_id = Column(Integer, ForeignKey("salary_payments.id", ondelete="RESTRICT"), nullable=False)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    action = Column(String(30), nullable=False)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
