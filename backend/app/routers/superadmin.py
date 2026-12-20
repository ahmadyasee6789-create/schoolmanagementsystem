from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import date, datetime, time, timedelta
from typing import Literal, Optional
from math import ceil
from pydantic import BaseModel, Field
from app.db.session import get_db
from app.models.users import User, OrganizationMember, Organization, SalesLead
from app.routers.auth import get_identity, subscription_status

router = APIRouter(prefix="/superadmin", tags=["Super Admin"])


# ── Guard: superadmin only ──
def require_superadmin(
    current_user: User = Depends(get_identity),
    db: Session = Depends(get_db)
):
    # Reload user to get is_superadmin field
    user = db.query(User).filter(User.id == current_user.id).first()
    if not user or not user.is_superadmin:
        raise HTTPException(status_code=403, detail="Superadmin access required")
    return user


# ── Schema for extend/activate ──
class ExtendPlanRequest(BaseModel):
    plan: Literal["basic", "standard", "premium"]
    start_date: date
    end_date: date


# ── GET all organizations ──
@router.get("/organizations")
def get_organizations(
    status: Optional[str] = None,   # filter by status
    db:     Session = Depends(get_db),
    _:      User    = Depends(require_superadmin),
):
    query = db.query(Organization)

    orgs = query.order_by(Organization.id.desc()).all()

    # Build response with admin info
    result = []
    for org in orgs:
        state = subscription_status(org)
        deadline = org.trial_ends_at if org.plan == "trial" else org.subscription_end_at
        if status and status != state:
            continue
        # Find the admin of this org
        admin_membership = db.query(OrganizationMember).filter(
            OrganizationMember.organization_id == org.id,
            OrganizationMember.role == "admin"
        ).first()

        admin_user = None
        if admin_membership:
            admin_user = db.query(User).filter(
                User.id == admin_membership.user_id
            ).first()

        # Count members and employees
        member_count = db.query(OrganizationMember).filter(
            OrganizationMember.organization_id == org.id
        ).count()

        result.append({
            "id":             org.id,
            "name":           org.name,
            "status":         state,
            "plan":           org.plan,
            "trial_ends_at":  org.trial_ends_at,
            "created_at":     org.created_at,
            "member_count":   member_count,
            "admin_name":     admin_user.full_name if admin_user else "—",
            "admin_email":    admin_user.email     if admin_user else "—",
            # days left in trial/plan
            "days_left": max(0, ceil((deadline - datetime.utcnow()).total_seconds() / 86400))
                         if deadline else None,
        })

    return result


# ── ACTIVATE / EXTEND a plan ──
@router.post("/organizations/{org_id}/activate")
def activate_organization(
    org_id:  int,
    payload: ExtendPlanRequest,
    db:      Session = Depends(get_db),
    _:       User    = Depends(require_superadmin),
):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    now = datetime.utcnow()
    start = datetime.combine(payload.start_date, time.min)
    if payload.end_date == date.max:
        raise HTTPException(422, "Choose an earlier end date")
    end = datetime.combine(payload.end_date + timedelta(days=1), time.min)
    if start > now or end <= now or end <= start:
        raise HTTPException(422, "The subscription dates must include today (UTC)")

    org.status = "active"
    org.plan = payload.plan
    org.subscription_start_at = start
    org.subscription_end_at = end
    lead = db.query(SalesLead).filter_by(tenant_id=org.id).first()
    if lead:
        lead.status = "converted"
    db.commit()
    return {"message": f"{org.name} activated", "expires_at": end}


@router.post("/organizations/{org_id}/suspend")
def suspend_organization(
    org_id: int,
    db:     Session = Depends(get_db),
    _:      User    = Depends(require_superadmin),
):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    org.status = "suspended"
    db.commit()

    return {"message": f"{org.name} has been suspended"}


# ── REACTIVATE a suspended org ──
@router.post("/organizations/{org_id}/reactivate")
def reactivate_organization(
    org_id: int,
    db:     Session = Depends(get_db),
    _:      User    = Depends(require_superadmin),
):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    if org.status != "suspended":
        raise HTTPException(409, "This school is not suspended")
    org.status = "trial" if org.plan == "trial" else "active"
    if subscription_status(org) == "expired":
        org.status = "expired"
    db.commit()

    return {"message": f"{org.name} has been reactivated"}


# ── GET dashboard stats ──
@router.get("/stats")
def get_stats(
    db: Session = Depends(get_db),
    _:  User    = Depends(require_superadmin),
):
    counts = {state: 0 for state in ("trial", "active", "expired", "suspended")}
    for org in db.query(Organization):
        state = subscription_status(org)
        if state in counts:
            counts[state] += 1
    return {"total": sum(counts.values()), **counts}


LeadStatus = Literal["new", "contacted", "interested", "negotiation", "approved", "rejected", "converted", "closed"]


class LeadUpdate(BaseModel):
    status: LeadStatus
    notes: str = Field(max_length=5000)


@router.get("/sales-leads")
def list_sales_leads(
    search: str = "",
    status: LeadStatus | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_superadmin),
):
    query = db.query(SalesLead)
    if status:
        query = query.filter_by(status=status)
    if search.strip():
        query = query.filter(SalesLead.school_name.icontains(search.strip(), autoescape=True))
    return query.order_by(SalesLead.id.desc()).all()


@router.patch("/sales-leads/{lead_id}")
def update_sales_lead(
    lead_id: int,
    payload: LeadUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_superadmin),
):
    lead = db.query(SalesLead).filter_by(id=lead_id).with_for_update().first()
    if not lead:
        raise HTTPException(404, "Sales lead not found")
    if lead.tenant_id and payload.status != "converted":
        raise HTTPException(409, "This request is already linked to an organization")
    lead.status = payload.status
    lead.notes = payload.notes.strip()
    db.commit()
    return {"id": lead_id}


@router.post("/sales-leads/{lead_id}/create-organization", status_code=201)
def create_organization_from_lead(lead_id: int, db: Session = Depends(get_db),
                                   actor: User = Depends(require_superadmin)):
    from sqlalchemy import func, text
    from sqlalchemy.exc import IntegrityError
    from app.routers.organizationInvite import new_invitation
    from app.crud.classroom import seed_grades
    from app.models.result_criteria import ResultCriteria
    # Serialize creation across requests with the same school/contact, including retries.
    db.query(User).filter_by(id=actor.id).with_for_update().one()
    lead = db.query(SalesLead).filter_by(id=lead_id).with_for_update().first()
    if not lead:
        raise HTTPException(404, "Sales lead not found")
    if lead.tenant_id:
        raise HTTPException(409, "An organization was already created for this request")
    if lead.status != "approved":
        raise HTTPException(409, "Approve the request before creating its organization")
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(820173)"))
    if db.query(Organization.id).filter(func.lower(Organization.name) == lead.school_name.lower()).first():
        raise HTTPException(409, "A school with this name already exists; review it first")
    now = datetime.utcnow()
    org = Organization(name=lead.school_name, status="trial", plan="trial", trial_start_at=now,
                       trial_ends_at=now + timedelta(days=3))
    try:
        db.add(org)
        db.flush()
        db.add(ResultCriteria(tenant_id=org.id, pass_percentage=50, promotion_percentage=50,
            allowed_failed_subjects=0, require_compulsory_subjects_pass=True))
        seed_grades(db, org.id)
        invitation, token = new_invitation(lead.email, org.id, "admin")
        db.add(invitation)
        lead.tenant_id, lead.status = org.id, "converted"
        db.flush()
        organization_id = org.id
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"organization_id": organization_id, "invitation_token": token,
            "message": "School created with a three-day trial. Share the secure invitation privately."}
