"""Public contact intake; requests never create tenants or accounts."""
import hashlib
from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.users import SalesLead
from app.services.school_registration import require_request_access

router = APIRouter(prefix="/school-requests", tags=["School requests"])

class SchoolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    school_name: str = Field(min_length=2, max_length=200)
    contact_person: str = Field(min_length=2, max_length=200)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=40, pattern=r"^[+0-9 ().-]+$")
    city: str = Field(min_length=2, max_length=120)
    student_count: int | None = Field(default=None, ge=0, le=1000000)
    message: str = Field(default="", max_length=3000)

@router.post("", status_code=202, dependencies=[Depends(require_request_access)])
def submit_request(payload: SchoolRequest, db: Session = Depends(get_db)):
    values = payload.model_dump()
    values["email"] = str(payload.email).lower()
    key = hashlib.sha256((values["email"] + "\0" + payload.school_name.casefold()).encode()).hexdigest()
    if not db.query(SalesLead.id).filter_by(request_key=key).first():
        db.add(SalesLead(**values, request_key=key, source="demo_request", status="new"))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if not db.query(SalesLead.id).filter_by(request_key=key).first():
                raise
    return {"message": "Thank you. Our team will contact you about your school request."}
