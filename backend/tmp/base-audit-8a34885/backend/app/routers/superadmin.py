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


LeadStatus = Literal["new", "contacted", "interested", "negotiation", "converted", "closed"]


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
    lead = db.get(SalesLead, lead_id)
    if not lead:
        raise HTTPException(404, "Sales lead not found")
    lead.status = payload.status
    lead.notes = payload.notes.strip()
    db.commit()
    return {"id": lead_id}
