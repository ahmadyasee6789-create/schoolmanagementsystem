from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


class WithdrawalCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    enrollment_id: int = Field(gt=0)
    withdrawal_date: date
    last_attendance_date: Optional[date] = None
    reason: str = Field(min_length=2, max_length=100)
    destination_school: Optional[str] = Field(default=None, max_length=255)
    remarks: Optional[str] = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.last_attendance_date and self.last_attendance_date > self.withdrawal_date:
            raise ValueError("Last attendance date cannot be after withdrawal date")
        if self.withdrawal_date > date.today():
            raise ValueError("Withdrawal date cannot be in the future")
        return self


class WithdrawalReverse(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    reversal_reason: str = Field(min_length=3, max_length=1000)


class ClearanceUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    fee_cleared: bool
    library_cleared: bool = False
    documents_cleared: bool = False
    administrative_remarks: Optional[str] = None


class ClearanceOut(ClearanceUpdate):
    checked_by: Optional[int] = None
    checked_at: Optional[datetime] = None


class WithdrawalOut(BaseModel):
    id: int
    student_id: int
    student_name: str
    admission_no: str
    enrollment_id: int
    session_id: int
    session_name: str
    classroom_id: Optional[int]
    class_name: Optional[str]
    withdrawal_date: date
    last_attendance_date: Optional[date]
    reason: str
    destination_school: Optional[str]
    remarks: Optional[str]
    status: str
    outstanding_balance: float
    approved_by: int
    approved_at: datetime
    reversed_by: Optional[int]
    reversed_at: Optional[datetime]
    reversal_reason: Optional[str]
    clearance: ClearanceOut


class WithdrawalAuditOut(BaseModel):
    id: int
    action: str
    details: Optional[str]
    actor_id: int
    created_at: datetime
