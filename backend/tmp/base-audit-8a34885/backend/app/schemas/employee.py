from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Optional, Literal
from datetime import date

class EmployeeCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    full_name: str = Field(min_length=1, max_length=200)
    email: Optional[str] = Field(default=None, max_length=254)
    phone: Optional[str] = Field(default=None, max_length=40)
    role: str = Field(min_length=1, max_length=80)
    joining_date: Optional[date] = None
    status: Literal["active", "inactive"] = "active"
    organization_member_id: Optional[int] = Field(default=None, gt=0)

class EmployeeUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    email: Optional[str] = Field(default=None, max_length=254)
    phone: Optional[str] = Field(default=None, max_length=40)
    role: Optional[str] = Field(default=None, min_length=1, max_length=80)
    joining_date: Optional[date] = None
    status: Optional[Literal["active", "inactive"]] = None
    organization_member_id: Optional[int] = Field(default=None, gt=0)

    @field_validator("full_name", "role", "status")
    @classmethod
    def nonnull(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value

class EmployeeResponse(EmployeeCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: Optional[str] = None
    source: str = "employee"
