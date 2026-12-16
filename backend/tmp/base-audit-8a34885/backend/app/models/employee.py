from sqlalchemy import Column, Integer, String, ForeignKey, Date, ForeignKeyConstraint, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import relationship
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
    joining_date = Column(Date, nullable=True)
    status = Column(String, default="active")

    organization = relationship("Organization",back_populates="employees")