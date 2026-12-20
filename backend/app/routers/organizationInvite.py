# routers/organization_invitations.py
import secrets
import hashlib
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr, Field, SecretStr
from typing import Literal
from sqlalchemy import func
from app.utils.hash import verify_password
from app.services.school_registration import AuthValidationRoute, require_request_access
from app.db.session import get_db
from app.routers.auth import get_current_user
from app.models.users import User, Invitation, OrganizationMember
from app.models.employee import Employee
from app.utils.hash import hash_password
from app.utils.email_sender import send_activation_email
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/organization/invitations", tags=["Organization Invitations"], route_class=AuthValidationRoute)


# Pydantic models
class InviteRequest(BaseModel):
    email: EmailStr
    role: Literal["admin", "manager", "accountant", "teacher"]


class AcceptInviteRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: SecretStr = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=200)


def new_invitation(email, organization_id, role):
    token = secrets.token_urlsafe(32)
    return Invitation(email=str(email).lower(), organization_id=organization_id, role=role,
        token="sha256:" + hashlib.sha256(token.encode()).hexdigest(),
        expires_at=datetime.utcnow() + timedelta(days=7), accepted=False), token


# Helper to get user's primary organization
def get_user_organization(user: User, db: Session, organization_id: int = None) -> OrganizationMember:
    query = db.query(OrganizationMember).filter(OrganizationMember.user_id == user.id)
    if organization_id:
        query = query.filter(OrganizationMember.organization_id == organization_id)
    membership = query.first()
    if not membership:
        raise HTTPException(status_code=403, detail="You are not a member of any organization")
    return membership



# ✅ GET all invitations
@router.get("")
def list_invitations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    logger.info(f"Listing invitations for user: {current_user.id}")
    membership = get_user_organization(current_user, db)
    # Invitation tokens grant the invited role when accepted. Treat listing them
    # as an administrative action, just like creating or revoking invitations.
    if membership.role != "admin":
        raise HTTPException(status_code=403, detail="Only organization admins can list invitations")
    rows = db.query(Invitation).filter(Invitation.organization_id == membership.organization_id).all()
    return [dict(id=row.id, email=row.email, role=row.role, accepted=row.accepted,
        status="accepted" if row.accepted else "pending", expires_at=row.expires_at,
        token=None if row.token.startswith("sha256:") else row.token) for row in rows]



# ✅ CREATE invitation
@router.post("")
def invite_user(
    data: InviteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = get_user_organization(current_user, db)
   
    if membership.role != "admin":
        raise HTTPException(status_code=403, detail="Only admins can invite users")
    # 2️⃣ Check if user already exists
    invited_user = db.query(User).filter(User.email == data.email).first()
    
    if invited_user:
        existing_membership = db.query(OrganizationMember).filter(
            OrganizationMember.user_id == invited_user.id
        ).first()

        if existing_membership:
            raise HTTPException(
                status_code=400,
                detail="User already belongs to an organization"
            )
   
    # 3️⃣ Check existing invite
    existing_invite = db.query(Invitation).filter(
        Invitation.email == data.email,
        Invitation.organization_id == membership.organization_id,
        Invitation.accepted == False
    ).first()

    if existing_invite:
        raise HTTPException(status_code=400, detail="Invitation already sent")

    # 4️⃣ Create invitation
    invite, token = new_invitation(data.email, membership.organization_id, data.role)

    db.add(invite)
    db.commit()
    db.refresh(invite)
    try:
       send_activation_email(to_email=data.email, invite_token=token)
    except Exception as e:
        logger.error(f"Failed to send invitation email to {data.email}: {str(e)}")

    return {"message": "Invitation created", "invitation_token": token}



# ✅ DELETE invitation
@router.delete("/{invite_id}")
def delete_invitation(
    invite_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = get_user_organization(current_user, db)
    
    invite = db.get(Invitation, invite_id)
    if not invite:
        raise HTTPException(status_code=404, detail="Invitation not found")
    
    if invite.organization_id != membership.organization_id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this invitation")
    
    if membership.role != "admin":
        raise HTTPException(status_code=403, detail="Only organization admins can delete invitations")
    
    db.delete(invite)
    db.commit()
    return {"success": True}


@router.post("/accept", dependencies=[Depends(require_request_access)])
def accept_invite(data: AcceptInviteRequest, db: Session = Depends(get_db)):
    # 1️⃣ Fetch invitation by token
    invite = db.query(Invitation).filter(
        Invitation.token.in_([data.token, "sha256:" + hashlib.sha256(data.token.encode()).hexdigest()]),
        Invitation.accepted == False
    ).with_for_update().first()
    
    if not invite or invite.expires_at <= datetime.utcnow() or invite.role not in {"admin", "manager", "accountant", "teacher"}:
        raise HTTPException(status_code=400, detail="Invalid or expired invite")

    # 2️⃣ Check if user already exists
    user = db.query(User).filter(func.lower(User.email) == invite.email.lower()).with_for_update().first()
    if user and (not user.is_active or not verify_password(data.password.get_secret_value(), user.hashed_password)):
        raise HTTPException(401, "Existing account: enter your current password or reset it before accepting")
    if user and db.query(OrganizationMember.id).filter(OrganizationMember.user_id == user.id,
            OrganizationMember.organization_id != invite.organization_id).first():
        raise HTTPException(409, "This account belongs to another school; use a separate account")
    if not user:
        if len(data.password.get_secret_value()) < 8:
            raise HTTPException(422, "New passwords must contain at least 8 characters")
        # Create new user
        user = User(
            email=invite.email,
            full_name=data.name,
            hashed_password=hash_password(data.password.get_secret_value()),
        )
        db.add(user)
        db.flush()  # ensures user.id is available

    # 3️⃣ Check existing membership safely
    membership = db.query(OrganizationMember).filter(
        OrganizationMember.user_id == user.id,
        OrganizationMember.organization_id == invite.organization_id
    ).first()

    if membership:
        raise HTTPException(status_code=400, detail="User already belongs to an organization")

    # 4️⃣ Add membership
    membership = OrganizationMember(
        user_id=user.id,
        organization_id=invite.organization_id,
        role=invite.role
    )
    db.add(membership)

    # 5️⃣ Mark invitation accepted
    existing_employee=db.query(Employee).filter(
        Employee.email==user.email,
        Employee.organization_id==invite.organization_id
    ).first()
    if not existing_employee:
        employee=Employee(
            full_name=data.name,
            email=user.email,
            organization_id=invite.organization_id,
            role=invite.role
        )
        db.add(employee)
    invite.accepted = True
    db.commit()
    return {
        "message": "Invitation accepted",
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.full_name
        }
    }
