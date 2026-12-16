from fastapi import APIRouter, Depends, HTTPException, Request, Response, status,Body
from pydantic import BaseModel, SecretStr, Field
from sqlalchemy.orm import Session
from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
import hashlib
from jose import JWTError, ExpiredSignatureError

from datetime import datetime, timedelta
from math import ceil
from app.crud.classroom import seed_grades
from  app.db.session import get_db
from  app.models.users import User, OrganizationMember, Organization, SalesLead
from app.schemas.user import UserCreate, UserLogin, UserOut
from fastapi.security import OAuth2PasswordBearer 
from  app.utils.hash import create_refresh_token, hash_password, verify_password, create_access_token
from app.services.school_registration import AuthValidationRoute, require_signup_access, signup_policy
from app.services.employee_passwords import Password, now_utc, require_current_credentials, set_password
from app.services.staff_permissions import require_staff_route
import logging
from  app.schemas.auth import RefreshTokenIn, CurrentUser
from app.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    REFRESH_TOKEN_EXPIRE_DAYS,
    decode_token,
)
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Auth"], route_class=AuthValidationRoute)

# ---------------- CONFIG ----------------
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

# ---------------- AUTH DEPENDENCY ----------------
from sqlalchemy.orm import joinedload

def subscription_status(org):
    deadline = org.trial_ends_at if org.status == "trial" else org.subscription_end_at
    if org.status in {"trial", "active"} and deadline and datetime.utcnow() >= deadline:
        return "expired"
    return org.status


def get_identity(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),

)->CurrentUser:
    try:
        payload = decode_token(token, "access")
        user_id = payload.get("user_id")

        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token payload")

        user = (
            db.query(User)
            .options(joinedload(User.organization_memberships))
            .filter(User.id == user_id)
            .first()
        )

        if not user or not user.is_active:
            raise HTTPException(status_code=401, detail="User not found or inactive")
        require_current_credentials(user, payload)
        if user.must_change_password:
            raise HTTPException(403, detail={"code": "PASSWORD_CHANGE_REQUIRED"})

        org_member = (
            user.organization_memberships[0]
            if user.organization_memberships
            else None
        )

        return CurrentUser(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            org_id=org_member.organization_id if org_member else None,
            org_role=org_member.role if org_member else None,
        )

    except ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
    request: Request = None,
) -> CurrentUser:
    identity = get_identity(token=token, db=db)
    if identity.org_id:
        org = db.get(Organization, identity.org_id)
        state = subscription_status(org) if org else "suspended"
        if state in {"expired", "suspended"}:
            raise HTTPException(403, detail={"code": "SUBSCRIPTION_RESTRICTED", "status": state})
    if request:
        require_staff_route(identity, request.method, request.url.path)
    return identity


@router.post("/login")
def login(data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user or not user.is_active or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    credential_version = user.credential_version or 0

    # Default values
    org_id   = None
    org_role = None
    org      = None

    # Check organization membership
    org_member = db.query(OrganizationMember).filter(
        OrganizationMember.user_id == user.id
    ).first()

    if org_member:
        org_id   = org_member.organization_id
        org_role = org_member.role
        org      = db.query(Organization).filter(
            Organization.id == org_id
        ).first()

    # Superadmin check
    is_superadmin = getattr(user, "is_superadmin", False)

    # Create tokens
    access_token = create_access_token(
        data={
            "sub":           user.email,
            "user_id":       user.id,
            "type":          "access",
            "org_id":        org_id,
            "org_role":      org_role,
            "is_superadmin": is_superadmin,
            "credential_version": credential_version,
        },
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )

    refresh_token = create_refresh_token(
        data={
            "user_id": user.id,
            "type":    "refresh",
            "credential_version": credential_version,
        },
        expires_delta=timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
    )

    # Calculate days left
    days_left = None
    if org and subscription_status(org) == "trial" and org.trial_ends_at:
        days_left = max(0, ceil((org.trial_ends_at - datetime.utcnow()).total_seconds() / 86400))

    # Redirect logic
    if is_superadmin:
        redirect = "/superadmin"
    elif org_member:
        redirect = "/"
    else:
        redirect = "/signup"
    if user.must_change_password:
        redirect = "/change-password"

    must_change_password = bool(user.must_change_password)
    user.last_login = now_utc()

    result = {
        "access_token": access_token,
        "expires_in":   ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "refresh_token": refresh_token,
        "user": {
            "id":            user.id,
            "full_name":     user.full_name,
            "email":         user.email,
            "org_id":        org_id,
            "org_role":      org_role,
            "org_name":      org.name if org else None,
            "must_change_password": must_change_password,
            "is_superadmin": is_superadmin,
        },
        "trial": {
            "days_left": days_left,
            "is_trial":  subscription_status(org) == "trial" if (org_member and org) else False,
        },
        "redirect": redirect,
    }
    db.commit()
    return result





# ---------------- CURRENT USER ----------------
@router.get("/me")
def me(db: Session = Depends(get_db), token: str = Depends(oauth2_scheme)):
    try:
       payload = decode_token(token, "access")
       user_id = payload.get("user_id")
       if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    require_current_credentials(user, payload)

    org_member = db.query(OrganizationMember).filter(
        OrganizationMember.user_id == user.id
    ).first()
    org_data = db.query(Organization).filter(
        Organization.id == org_member.organization_id
    ).first() if org_member else None

    lead = db.query(SalesLead).filter_by(tenant_id=org_data.id).first() if org_data else None
    return {
        "subscription": {
            "status": subscription_status(org_data),
            "plan": org_data.plan,
            "trial_end_at": org_data.trial_ends_at.isoformat() + "Z" if org_data.trial_ends_at else None,
            "school_name": org_data.name,
            "email": lead.email if lead else user.email,
            "phone": lead.phone if lead else None,
        } if org_data and not user.is_superadmin else None,
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "org_role": org_member.role if org_member else None,
        "org_id": org_member.organization_id if org_member else None,
        "org_name": org_data.name if org_data else None,
        "must_change_password": user.must_change_password,
        "is_superadmin": getattr(user, "is_superadmin", False),   # ← add this
    }







class PasswordChange(BaseModel):
    current_password: SecretStr = Field(max_length=1024)
    new_password: Password


@router.post("/change-password", status_code=204)
def change_password(data: PasswordChange, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        claims = decode_token(token, "access")
    except JWTError:
        raise HTTPException(401, "Invalid or expired session") from None
    user = db.query(User).filter_by(id=claims.get("user_id")).with_for_update().first()
    if not user or not user.is_active:
        raise HTTPException(401, "Invalid or expired session")
    require_current_credentials(user, claims)
    current = data.current_password.get_secret_value()
    new = data.new_password.get_secret_value()
    if not verify_password(current, user.hashed_password):
        raise HTTPException(400, "Current password is incorrect")
    if current == new:
        raise HTTPException(422, "Choose a different password")
    set_password(user, new, temporary=False)
    db.commit()
    return Response(status_code=204)


@router.get("/signup-policy")
def get_signup_policy():
    from fastapi.responses import JSONResponse
    return JSONResponse(signup_policy(), headers={'Cache-Control': 'no-store'})


@router.post("/signup", dependencies=[Depends(require_signup_access)])
def signup(payload: UserCreate, db: Session = Depends(get_db)):
    try:
        # Serialize equivalent email registrations without a schema change.
        # The existing users.email unique constraint remains the backstop.
        canonical_email = str(payload.email).lower()
        email_lock = int.from_bytes(hashlib.sha256(('school-signup:' + canonical_email).encode()).digest()[:8], 'big', signed=True)
        db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': email_lock})
        # Check existing email
        if db.query(User).filter(func.lower(User.email) == canonical_email).first():
            raise HTTPException(status_code=400, detail="Email already registered")

        # Create user
        new_user = User(
            full_name=payload.full_name,
            email=payload.email,
            hashed_password=hash_password(payload.password.get_secret_value()),
            is_superadmin=False,
        )
        db.add(new_user)
        db.flush()  # 👈 no commit yet

        # Create organization
        now = datetime.utcnow()
        new_org = Organization(
            name=payload.organization_name,
            status=        "trial",          # instant access!
           plan=          "trial",
           trial_start_at=now,
           trial_ends_at=now + timedelta(days=3),
        )
        db.add(new_org)
        db.flush()

        from app.models.result_criteria import ResultCriteria
        db.add(ResultCriteria(tenant_id=new_org.id, pass_percentage=50, promotion_percentage=50,
                              allowed_failed_subjects=0, require_compulsory_subjects_pass=True))

        # Seed classrooms
        seed_grades(db, new_org.id)

        # Create org membership (admin)
        org_member = OrganizationMember(
            user_id=new_user.id,
            organization_id=new_org.id,
            role="admin"
        )
        db.add(org_member)
        db.add(SalesLead(tenant_id=new_org.id, school_name=new_org.name,
                         contact_person=new_user.full_name, email=new_user.email,
                         phone=(payload.phone or "").strip() or None))

        # ✅ One commit only
        db.flush()
        response = {
            "message": "Organization created",
            "user_id": new_user.id,
            "organization_id": new_org.id,
            "role": "admin"
        }
        db.commit()
        return response

    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Registration conflicted with an existing account. Please sign in or retry with a different email.') from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, 'Could not confirm registration. Try signing in before submitting again.') from None
    except Exception:
        db.rollback()
        raise


     

        

   
    
@router.post("/refresh")
def refresh_token(payload: RefreshTokenIn, db: Session = Depends(get_db)):
    try:
        payload_data = decode_token(payload.refresh_token, "refresh")

        user_id = payload_data.get("user_id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid refresh token")

        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.is_active:
            raise HTTPException(status_code=401, detail="User not found or inactive")
        require_current_credentials(user, payload_data)
        claims = {"user_id": user_id, "credential_version": user.credential_version or 0}

        new_access_token = create_access_token(
            data=claims,
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        )

        new_refresh_token = create_refresh_token(
            data=claims,
            expires_delta=timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
        )

        return {
            "access_token": new_access_token,
            "refresh_token": new_refresh_token,
            "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }

    except ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Refresh token expired")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
