import base64
import binascii
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.services.employee_passwords import Password

EmployeeRole = Literal["admin", "manager", "accountant", "teacher", "staff"]
EmployeeStatus = Literal["active", "inactive"]


class EmployeeProfile(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=3, max_length=40, pattern=r"^[0-9+(). -]+$")
    government_id: str | None = Field(default=None, min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9 -]+$")
    address: str | None = Field(default=None, max_length=500)
    role: EmployeeRole
    joining_date: date
    status: EmployeeStatus = "active"
    profile_photo: str | None = Field(default=None, max_length=350_000)
    login_enabled: bool = True

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.lower() if value else value

    @field_validator("profile_photo")
    @classmethod
    def validate_photo(cls, value):
        if value is None:
            return value
        header, _, encoded = value.partition(",")
        signatures = {
            "data:image/jpeg;base64": b"\xff\xd8\xff",
            "data:image/png;base64": b"\x89PNG\r\n\x1a\n",
        }
        try:
            decoded = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("Invalid profile photo encoding") from None
        if header not in signatures or not decoded.startswith(signatures[header]) or len(decoded) > 256_000:
            raise ValueError("Choose a JPEG or PNG image under 250 KB")
        return value


class EmployeeCreate(EmployeeProfile):
    temporary_password: Password | None = None


class EmployeeUpdate(EmployeeProfile):
    temporary_password: Password | None = None


class EmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str | None
    phone: str | None
    role: str
    joining_date: date | None
    status: str | None
    organization_member_id: int | None
    source: str = "employee"
    login_enabled: bool


class EmployeeDetail(EmployeeResponse):
    government_id: str | None
    address: str | None
    profile_photo: str | None
    created_at: datetime
    updated_at: datetime
    last_login: datetime | None
    has_login: bool


class EmployeePage(BaseModel):
    items: list[EmployeeResponse]
    total: int


class EmployeeSaved(BaseModel):
    employee: EmployeeDetail
    temporary_password: str | None = None


class EmployeeReset(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024, repr=False)
