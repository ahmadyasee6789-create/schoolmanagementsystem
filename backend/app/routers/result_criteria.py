from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.result_criteria import ResultCriteria
from app.models.users import User
from app.routers.auth import get_current_user
from app.schemas.result_criteria import ResultCriteriaResponse, ResultCriteriaUpdate

router = APIRouter(prefix="/result-criteria", tags=["Result Criteria"])


def get_or_create(db: Session, tenant_id: int):
    criteria = db.query(ResultCriteria).filter_by(tenant_id=tenant_id).first()
    if criteria is None:
        criteria = ResultCriteria(tenant_id=tenant_id, pass_percentage=50, promotion_percentage=50,
                                  allowed_failed_subjects=0, require_compulsory_subjects_pass=True)
        db.add(criteria)
        db.flush()
    return criteria


@router.get("", response_model=ResultCriteriaResponse)
def read_result_criteria(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if current_user.org_id is None:
        raise HTTPException(403, "User is not a member of a school")
    criteria = get_or_create(db, current_user.org_id)
    db.commit()
    return criteria


@router.put("", response_model=ResultCriteriaResponse)
def update_result_criteria(payload: ResultCriteriaUpdate, db: Session = Depends(get_db),
                           current_user: User = Depends(get_current_user)):
    if current_user.org_id is None:
        raise HTTPException(403, "User is not a member of a school")
    if current_user.org_role != "admin":
        raise HTTPException(403, "Only school administrators can update result criteria")
    criteria = get_or_create(db, current_user.org_id)
    for key, value in payload.model_dump().items():
        setattr(criteria, key, value)
    db.commit()
    db.refresh(criteria)
    return criteria
