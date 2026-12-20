from sqlalchemy import (
    String, Boolean, ForeignKey, Text, DateTime, UniqueConstraint, LargeBinary, Integer
)
from sqlalchemy.orm import (
    Mapped, mapped_column, relationship
)
from datetime import datetime
from typing import List, Optional
from app.db.base import Base
from app.models.students import Student


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    hashed_password: Mapped[Optional[str]] = mapped_column(String)
    is_superadmin:   Mapped[bool]     = mapped_column(Boolean, default=False)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    credential_version: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )

    

    organization_memberships = relationship(
    "OrganizationMember",
    back_populates="user",
    cascade="all, delete-orphan",
)


class Role(Base):
    __tablename__ = "employee_roles"

    name: Mapped[str] = mapped_column(String(20), primary_key=True)


    



# Define OrganizationMember first
class OrganizationMember(Base):
    __tablename__ = "organization_members"
    __table_args__ = (
    UniqueConstraint("user_id", "organization_id"),
    UniqueConstraint("id", "organization_id", name="uq_member_id_org"),
)

 
    id:Mapped[int] = mapped_column( primary_key=True, index=True)
    user_id:Mapped[int] = mapped_column( ForeignKey("users.id"), nullable=True)
    organization_id:Mapped[int] = mapped_column( ForeignKey("organizations.id"), nullable=False)
    role:Mapped[str] = mapped_column( String, nullable=False)

    user:Mapped["User"] = relationship(back_populates="organization_memberships")
    organization:Mapped["Organization"] = relationship( back_populates="members")
    class_subjects = relationship("ClassSubject", back_populates="teacher")
    classroom = relationship("Classroom", back_populates="class_teacher")


# Then define Organization
class Organization(Base):       
    __tablename__ = "organizations"
    id:Mapped[int] = mapped_column( primary_key=True, index=True)
    name:Mapped[str] = mapped_column(String, nullable=False)
    logo: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True, deferred=True)
    status: Mapped[str] = mapped_column(String, default="trial")
    plan: Mapped[str] = mapped_column(String, default="trial")
    trial_start_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    subscription_start_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    subscription_end_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    trial_ends_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    created_at:Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


    members:Mapped[List[OrganizationMember]] = relationship(
        
        back_populates="organization",
        cascade="all, delete-orphan"
    )
    students: Mapped[List["Student"]] = relationship(
    back_populates="organization",
    cascade="all, delete-orphan"
)
    fee_transactions = relationship(
    "FeeTransaction",
    back_populates="organization",
    cascade="all, delete-orphan"
)
    expenses=relationship(
        "Expense",
        back_populates="organization",
        cascade="all, delete-orphan"   )
    expense_categories=relationship(
        "ExpenseCategory",
        back_populates="organization",
        cascade="all, delete-orphan")
    exams=relationship(
        "Exam",
        back_populates="organization",
        cascade="all, delete-orphan")
    subjects=relationship(
        "Subject",
        back_populates="organization",
        cascade="all, delete-orphan")
    grades=relationship(
        "Grade",
        back_populates="organization",
        cascade="all, delete-orphan")
    classrooms=relationship(
        "Classroom",
        back_populates="organization",
        cascade="all, delete-orphan"
    )
    session=relationship(
        "AcademicSession",
        back_populates="organization",
        cascade="all, delete-orphan")
    terms=relationship(
        "Term",
        back_populates="organization",
        cascade="all, delete-orphan"    )
    employees=relationship(
        "Employee",
        back_populates="organization",
        cascade="all, delete-orphan"    )


     #invitations
class Invitation(Base):
    __tablename__ = "invitations"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String, index=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"))
    role: Mapped[str] = mapped_column(String)
    token: Mapped[str] = mapped_column(String, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SalesLead(Base):
    __tablename__ = "sales_leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[Optional[int]] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, nullable=True)
    school_name: Mapped[str] = mapped_column(String)
    contact_person: Mapped[str] = mapped_column(String)
    email: Mapped[str] = mapped_column(String)
    phone: Mapped[Optional[str]] = mapped_column(String)
    source: Mapped[str] = mapped_column(String, default="signup")
    city: Mapped[Optional[str]] = mapped_column(String(120))
    student_count: Mapped[Optional[int]] = mapped_column(Integer)
    message: Mapped[Optional[str]] = mapped_column(Text)
    request_key: Mapped[Optional[str]] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String, default="new")
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
