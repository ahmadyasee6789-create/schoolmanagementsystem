from dotenv import load_dotenv
import os
from contextlib import asynccontextmanager

load_dotenv()


from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import fee_voucher
from app.routers import students
from app.routers import student_withdrawals
from app.routers import dashboard
from app.routers import auth
from app.routers import classes
from app.routers import organizationInvite
from app.routers import organization_team
from app.routers import organization_profile
from app.routers import student_fee
from app.routers import fee_structure
from app.routers import acadmic_session
from app.routers import expenses
from app.routers import attendance
from app.routers import grades
from app.routers import subjects
from app.routers import terms
from app.routers import exams
from app.routers import exam_timetable, class_timetable
from app.routers import grade_scales
from app.routers import result_criteria
from app.routers import exam_papers
from app.routers import exams_results
from app.routers import dmc
from app.routers import payroll
from app.routers import promotion
from app.routers import reports
from app.routers import employees
from app.routers import superadmin
from starlette.middleware.trustedhost import TrustedHostMiddleware
from app.security import validate_security_configuration
from app.db.redis import redis_client
from app.db.session import engine
from app.services.api_cache import initialize_cache
from app.services.api_rate_limit import enforce_api_rate_limit, validate_rate_configuration


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_security_configuration()
    validate_rate_configuration()
    # Startup executes before request handling; the existing database and Redis
    # clients are synchronous, as are the endpoint dependencies that use them.
    initialize_cache(engine)
    try:
        yield
    finally:
        redis_client.close()


app = FastAPI(redirect_slashes=True, lifespan=lifespan,
              dependencies=[Depends(enforce_api_rate_limit)])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["*"])
# ✅ Use regex to allow ALL Vercel preview deployments
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://schoolmanagementsystem-b6r46g4qg.vercel.app",
        "https://schoolmanagementsystem-beta.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(student_withdrawals.router)
app.include_router(students.router)
app.include_router(dashboard.router)
app.include_router(auth.router)
app.include_router(classes.router)
app.include_router(organizationInvite.router)
from app.routers import school_requests
app.include_router(school_requests.router)
app.include_router(organization_team.router)
app.include_router(organization_profile.router)
app.include_router(student_fee.router)
app.include_router(fee_structure.router)    
app.include_router(acadmic_session.router)
app.include_router(expenses.router)
app.include_router(attendance.router)
app.include_router(grades.router)
app.include_router(subjects.router)
app.include_router(subjects.router, prefix="/api", include_in_schema=False)
app.include_router(terms.router)
app.include_router(exams.router)    
app.include_router(exam_timetable.router)
app.include_router(class_timetable.router)
app.include_router(grade_scales.router)
app.include_router(result_criteria.router)
app.include_router(result_criteria.router, prefix="/api", include_in_schema=False)
app.include_router(exam_papers.router)
app.include_router(exams_results.router)
app.include_router(dmc.router)
app.include_router(payroll.router)
app.include_router(promotion.router)
app.include_router(reports.router)
app.include_router(employees.router)
app.include_router(superadmin.router)
app.include_router(fee_voucher.router)
