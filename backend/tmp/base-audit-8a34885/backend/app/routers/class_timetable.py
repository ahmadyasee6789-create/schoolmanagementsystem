from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.class_timetable import ClassTimetable, Period, SubjectWeeklyLoad, TimetableSettings
from app.models.classroom import Classroom, Grade
from app.models.academic_session import AcademicSession
from app.models.exams import ClassSubject, Subject
from app.models.users import OrganizationMember
from app.routers.auth import get_current_user
from app.schemas.class_timetable import ScheduleInput, ScheduleSave, SettingsInput
from app.services.class_timetable import build_schedule, lock_school, periods_for, teachers_for, working_days

router = APIRouter(prefix="/timetables", tags=["Class Timetables"])


def scope(user, admin=False):
    if not user.org_id or user.org_role not in (("admin",) if admin else ("admin", "teacher", "student")):
        raise HTTPException(403, "Timetable access denied")
    return user.org_id


@router.get("")
def timetable_data(db: Session = Depends(get_db), user=Depends(get_current_user)):
    org = scope(user)
    admin = user.org_role == "admin"
    rooms = db.query(Classroom, Grade.name).join(Grade).filter(
        Classroom.organization_id == org, Grade.organization_id == org, Classroom.is_active.is_(True),
    ).all()
    periods = periods_for(db, org)
    days = working_days(db, org)
    teacher_rows = teachers_for(db, org)
    teachers = {member.id: account.full_name for member, account in teacher_rows}
    query = db.query(ClassTimetable, Subject.name).join(Subject).join(Classroom).filter(
        ClassTimetable.organization_id == org, Subject.organization_id == org, Classroom.organization_id == org,
        Subject.session_id == Classroom.academic_year_id, Classroom.is_active.is_(True),
    )
    if user.org_role == "teacher":
        member = db.query(OrganizationMember).filter_by(organization_id=org, user_id=user.id, role="teacher").one()
        query = query.filter(ClassTimetable.teacher_id == member.id)
    if user.org_role == "student":
        query = query.join(AcademicSession, Classroom.academic_year_id == AcademicSession.id).filter(
            AcademicSession.organization_id == org, AcademicSession.is_active.is_(True),
        )
        active_years = {row.id for row in db.query(AcademicSession.id).filter_by(organization_id=org, is_active=True)}
        rooms = [(room, grade) for room, grade in rooms if room.academic_year_id in active_years]
    entries = [dict(classroom_id=row.classroom_id, day_of_week=row.day_of_week, period_id=row.period_id,
                    subject_id=row.subject_id, subject=name, teacher_id=row.teacher_id,
                    teacher=teachers.get(row.teacher_id), generated=row.generated) for row, name in query.all()]
    assignments = []
    if admin:
        loads = {(row.classroom_id, row.subject_id): row.periods_per_week for row in
                 db.query(SubjectWeeklyLoad).filter_by(organization_id=org)}
        assignments = [dict(classroom_id=row.classroom_id, subject_id=subject.id, subject=subject.name,
                            teacher_id=row.teacher_member_id, periods_per_week=loads.get((row.classroom_id, subject.id), 1))
                       for row, subject in db.query(ClassSubject, Subject).join(Subject).join(Classroom).filter(
                           Subject.organization_id == org, Classroom.organization_id == org,
                           Subject.session_id == Classroom.academic_year_id)]
    return dict(working_days=days, periods=periods, entries=entries, assignments=assignments,
                classrooms=[dict(id=room.id, name=f"{grade} {room.section}", year=room.academic_year_id) for room, grade in rooms],
                years=[dict(id=row.id, name=row.name) for row in db.query(AcademicSession).filter_by(organization_id=org)],
                teachers=[dict(id=key, name=value) for key, value in teachers.items()] if admin else [])


@router.put("/settings")
def save_settings(payload: SettingsInput, db: Session = Depends(get_db), user=Depends(get_current_user)):
    org = scope(user, admin=True)
    lock_school(db, org)
    if not payload.working_days <= set(range(7)):
        raise HTTPException(422, "Invalid working days")
    ordered = payload.periods
    if any(not p.name.strip() or p.start_time.tzinfo or p.end_time.tzinfo or p.start_time >= p.end_time for p in ordered):
        raise HTTPException(422, "Every period needs a name and valid local times")
    by_time = sorted(ordered, key=lambda p: p.start_time)
    if any(a.end_time > b.start_time for a, b in zip(by_time, by_time[1:])):
        raise HTTPException(422, "Periods must not overlap")
    existing = {p.id: p for p in periods_for(db, org)}
    ids = [p.id for p in ordered if p.id is not None]
    if len(ids) != len(set(ids)) or set(ids) - existing.keys():
        raise HTTPException(422, "Invalid period IDs")
    used = db.query(ClassTimetable.period_id, ClassTimetable.day_of_week).filter_by(organization_id=org).distinct().all()
    usable = {p.id for p in ordered if not p.is_break}
    if any(period not in usable or day not in payload.working_days for period, day in used):
        raise HTTPException(409, "Clear affected timetables before removing their teaching slots")
    for key in existing.keys() - set(ids):
        db.delete(existing[key])
    for index, incoming in enumerate(ordered):
        period = existing.get(incoming.id) or Period(organization_id=org)
        for key, value in incoming.model_dump(exclude={"id"}).items():
            setattr(period, key, value)
        period.sort_order = index
        db.add(period)
    settings = db.get(TimetableSettings, org) or TimetableSettings(organization_id=org)
    settings.working_days = sorted(payload.working_days)
    db.add(settings)
    db.commit()
    return {"saved": True}


@router.post("/generate")
def generate(payload: ScheduleInput, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return build_schedule(db, scope(user, admin=True), payload, generate=True)


@router.put("")
def save(payload: ScheduleSave, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return build_schedule(db, scope(user, admin=True), payload, save=True)


@router.delete("/{classroom_id}")
def clear(classroom_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    org = scope(user, admin=True)
    lock_school(db, org)
    if not db.query(Classroom.id).filter_by(id=classroom_id, organization_id=org).first():
        raise HTTPException(404, "Classroom not found")
    db.query(ClassTimetable).filter_by(organization_id=org, classroom_id=classroom_id).delete()
    db.commit()
    return {"cleared": True}
