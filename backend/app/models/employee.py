from sqlalchemy import Boolean, Column, Integer, String, ForeignKey, Date, DateTime, Text, ForeignKeyConstraint, UniqueConstraint, CheckConstraint, func
from sqlalchemy.orm import deferred, relationship
from app.db.base import Base

class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)

    organization_id = Column(
        Integer,
        ForeignKey("organizations.id"),
        
        nullable=True
    )

    organization_member_id = Column(Integer, nullable=True)
    __table_args__ = (
        CheckConstraint("organization_member_id IS NULL OR organization_id IS NOT NULL", name="ck_employee_link_has_org"),
        UniqueConstraint("organization_member_id", name="uq_employee_member"),
        ForeignKeyConstraint(["organization_member_id", "organization_id"],
                             ["organization_members.id", "organization_members.organization_id"],
                             name="fk_employee_member_org", ondelete="RESTRICT"),
    )

    full_name = Column(String, nullable=False)
    phone = Column(String, nullable=True)
    email = Column(String, nullable=True)
    role= Column(String,nullable=False)
    # Payroll-only staff (for example guards and cleaners) do not need a user account.
    login_enabled = Column(Boolean, nullable=False, server_default="true")
    joining_date = Column(Date, nullable=True)
    status = Column(String, default="active")
    government_id = Column(String(40))
    address = Column(String(500))
    profile_photo = deferred(Column(Text))
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)

    organization = relationship("Organization",back_populates="employees")
