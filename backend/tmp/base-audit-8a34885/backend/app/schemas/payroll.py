from decimal import Decimal
from pydantic import BaseModel, BeforeValidator, Field, field_validator, model_validator
from datetime import date, datetime
from typing import Annotated, Optional, Literal


def _reject_boolean_amount(value):
    if isinstance(value, bool):
        raise ValueError("A monetary amount must be a number")
    return value


SalaryAmount = Annotated[
    Decimal,
    BeforeValidator(_reject_boolean_amount),
    Field(ge=0, le=Decimal("99999999.99"), max_digits=10, decimal_places=2, allow_inf_nan=False),
]


class StaffSalaryCreate(BaseModel):
    employee_id: int
    base_salary: SalaryAmount
    pay_frequency: Literal["monthly"] = "monthly"
    effective_from: date
    effective_to: Optional[date] = None


    @model_validator(mode="after")
    def dates_valid(self):
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("Effective to must not precede effective from")
        return self


class StaffSalaryUpdate(BaseModel):
    base_salary: Optional[SalaryAmount] = None
    pay_frequency: Optional[Literal["monthly"]] = None
    effective_to: Optional[date] = None

    @field_validator("base_salary", "pay_frequency")
    @classmethod
    def reject_explicit_null_salary(cls, value):
        if value is None:
            raise ValueError("Base salary cannot be null")
        return value


class StaffSalaryResponse(BaseModel):
    id: int
    organization_id: int
    employee_id: int
    base_salary: float
    pay_frequency: str
    effective_from: date
    effective_to: Optional[date]
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class SalaryGenerate(BaseModel):
    employee_id: int
    month: int = Field(..., ge=1, le=12)
    year: int = Field(ge=2000, le=2100)


class SalaryPay(BaseModel):
    payment_method: Literal["cash", "bank_transfer", "cheque", "online"]
    payment_reference: str = Field(min_length=1, max_length=100)

    @field_validator("payment_reference")
    @classmethod
    def reference_required(cls, value):
        if not value.strip():
            raise ValueError("Payment reference is required")
        return value.strip()

    payment_notes: Optional[str] = Field(default=None, max_length=2000)
    paid_date: date = Field(default_factory=date.today)

    @field_validator("paid_date")
    @classmethod
    def not_future(cls, value):
        if value > date.today():
            raise ValueError("Payment date cannot be in the future")
        return value
    deductions: Optional[SalaryAmount] = Decimal("0")
    bonus: Optional[SalaryAmount] = Decimal("0")


class PaymentReversal(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


class SalaryPaymentResponse(BaseModel):
    payment_reference: Optional[str] = None
    payment_notes: Optional[str] = None
    recorded_by: Optional[int] = None
    recorded_at: Optional[datetime] = None

    id: int
    organization_id: int
    employee_id: int
    salary_id: Optional[int]
    month: int
    year: int
    gross_amount: float
    deductions: float
    bonus: float
    net_amount: float
    paid_date: Optional[date]
    payment_method: Optional[str]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True
