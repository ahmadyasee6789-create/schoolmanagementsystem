from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import and_
from sqlalchemy.orm import Session
from pydantic import ValidationError

from app.db.session import get_db
from app.models.academic_session import AcademicSession
from app.models.classroom import Classroom, Grade
from app.models.exams import Exam, ExamPaper, ExamTimetableEntry, Subject, Term
from app.models.users import Organization, OrganizationMember, User
from app.routers.auth import get_current_user
from app.models.exams import SchoolHoliday
from app.schemas.exam_generation import GenerateRequest, SaveRequest
from app.services.exam_generation import generate_exam_timetable, rules_for
from app.schemas.exam_timetable import ExamTimetableOut, ExamTimetableWrite, TimetableOptions
from app.services.grade_scales import require_admin
from app.services import api_cache

router = APIRouter(prefix="/exam-timetable", tags=["Exam Timetable"])


def _organization_id(user):
    if user.org_id is None:
        raise HTTPException(403, "School membership is required")
    return user.org_id


def _require_generator_admin(user):
    org_id = _organization_id(user)
    if user.org_role != "admin":
        raise HTTPException(403, "Only school administrators can generate timetables")
    return org_id


@router.get("/generator-settings")
def generator_settings(db: Session = Depends(get_db), user=Depends(get_current_user)):
    org_id = _require_generator_admin(user)
    return {"rules": rules_for(db, org_id), "holidays": [
        day for day, in db.query(SchoolHoliday.day).filter_by(organization_id=org_id).order_by(SchoolHoliday.day)
    ]}


@router.put("/generator-holidays/{day}", status_code=204)
def add_holiday(day: date, db: Session = Depends(get_db), user=Depends(get_current_user)):
    org_id = _require_generator_admin(user)
    db.query(Organization.id).filter_by(id=org_id).with_for_update().one()
    if not db.query(SchoolHoliday.id).filter_by(organization_id=org_id, day=day).first():
        db.add(SchoolHoliday(organization_id=org_id, day=day))
        db.commit()
    return Response(status_code=204)


@router.delete("/generator-holidays/{day}", status_code=204)
def remove_holiday(day: date, db: Session = Depends(get_db), user=Depends(get_current_user)):
    org_id = _require_generator_admin(user)
    db.query(Organization.id).filter_by(id=org_id).with_for_update().one()
    db.query(SchoolHoliday).filter_by(organization_id=org_id, day=day).delete()
    db.commit()
    return Response(status_code=204)


@router.post("/generate")
def preview_generated_timetable(payload: GenerateRequest, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return generate_exam_timetable(db, _require_generator_admin(user), payload)


@router.post("/generate/save", status_code=201)
def save_generated_timetable(payload: SaveRequest, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return generate_exam_timetable(db, _require_generator_admin(user), payload, save=True)


def _entry_query(db: Session, org_id: int):
    return (
        db.query(ExamTimetableEntry, Exam, AcademicSession, Classroom, Grade, Subject, OrganizationMember, User)
        .join(Exam, and_(ExamTimetableEntry.exam_id == Exam.id, Exam.organization_id == org_id))
        .join(Term, and_(Exam.term_id == Term.id, Term.organization_id == org_id))
        .join(AcademicSession, and_(Term.academic_year_id == AcademicSession.id, AcademicSession.organization_id == org_id))
        .join(ExamPaper, and_(ExamTimetableEntry.exam_paper_id == ExamPaper.id, ExamPaper.exam_id == Exam.id))
        .join(Classroom, and_(ExamPaper.classroom_id == Classroom.id, Classroom.organization_id == org_id))
        .join(Grade, and_(Classroom.grade_id == Grade.id, Grade.organization_id == org_id))
        .join(Subject, and_(ExamPaper.subject_id == Subject.id, Subject.organization_id == org_id))
        .outerjoin(OrganizationMember, and_(ExamTimetableEntry.invigilator_member_id == OrganizationMember.id,
                                           OrganizationMember.organization_id == org_id))
        .outerjoin(User, User.id == OrganizationMember.user_id)
        .filter(ExamTimetableEntry.organization_id == org_id)
    )


def _serialize(row):
    entry, exam, session, classroom, grade, subject, member, user = row
    return ExamTimetableOut(
        id=entry.id, exam_id=exam.id, exam_paper_id=entry.exam_paper_id,
        exam_name=exam.name, exam_published=exam.is_published,
        academic_year_id=session.id, academic_year=session.name,
        classroom_id=classroom.id, classroom_name=grade.name, section=classroom.section,
        subject_id=subject.id, subject_name=subject.name,
        exam_date=entry.exam_date, start_time=entry.start_time, end_time=entry.end_time,
        duration_minutes=entry.duration_minutes, room=entry.room,
        invigilator_member_id=entry.invigilator_member_id,
        invigilator_name=user.full_name if user else None, instructions=entry.instructions,
    )


@router.get("/options", response_model=TimetableOptions)
def get_options(
    academic_year_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = _organization_id(current_user)
    key = None
    if api_cache.cache_enabled():
        revision = db.execute(api_cache.revision_query(org_id, "exam_options")).scalar_one_or_none()
        key = api_cache.cache_key("exam_options", revision, current_user, academic_year_id=academic_year_id)
        cached = api_cache.read_cache(key)
        if cached is not None:
            try:
                return TimetableOptions.model_validate(cached)
            except ValidationError:
                pass  # A malformed cache value is replaced by the authorized SQL result.
    years = db.query(AcademicSession).filter_by(organization_id=org_id).order_by(AcademicSession.start_date.desc()).all()
    selected_id = academic_year_id or next((year.id for year in years if year.is_active), None)
    selected = next((year for year in years if year.id == selected_id), None)
    if selected_id and selected is None:
        raise HTTPException(404, "Academic year not found")

    exams = []
    papers = []
    if selected:
        exam_rows = db.query(Exam).join(Term, Exam.term_id == Term.id).filter(
            Exam.organization_id == org_id, Term.organization_id == org_id,
            Term.academic_year_id == selected.id,
        ).order_by(Exam.start_date.desc(), Exam.id.desc()).all()
        if current_user.org_role != "admin":
            exam_rows = [exam for exam in exam_rows if exam.is_published]
        exams = [{"id": exam.id, "name": exam.name, "start_date": exam.start_date,
                  "end_date": exam.end_date, "is_published": exam.is_published,
                  "is_locked": exam.is_locked} for exam in exam_rows]
        paper_rows = db.query(ExamPaper, Exam, Classroom, Grade, Subject).join(
            Exam, ExamPaper.exam_id == Exam.id
        ).join(Term, Exam.term_id == Term.id).join(
            Classroom, ExamPaper.classroom_id == Classroom.id
        ).join(Grade, Classroom.grade_id == Grade.id).join(
            Subject, ExamPaper.subject_id == Subject.id
        ).filter(
            Exam.organization_id == org_id, Term.organization_id == org_id,
            Term.academic_year_id == selected.id, Classroom.organization_id == org_id,
            Grade.organization_id == org_id, Subject.organization_id == org_id,
            Subject.session_id == selected.id,
        ).order_by(Exam.start_date.desc(), Grade.display_order, Classroom.section, Subject.name).all()
        visible_exam_ids = {exam.id for exam in exam_rows}
        paper_rows = [row for row in paper_rows if row[1].id in visible_exam_ids]
        papers = [{"id": paper.id, "exam_id": exam.id, "classroom_id": classroom.id,
                   "subject_id": subject.id, "exam_name": exam.name,
                   "classroom_name": grade.name, "section": classroom.section, "grade_id": grade.id,
                   "timetable_priority": subject.timetable_priority,
                   "subject_name": subject.name} for paper, exam, classroom, grade, subject in paper_rows]

    result = TimetableOptions(
        academic_years=[{"id": year.id, "name": year.name, "is_active": year.is_active} for year in years],
        selected_academic_year_id=selected_id, exams=exams, exam_papers=papers,
    )
    api_cache.write_cache(key, result.model_dump(mode="json"), api_cache.EXAM_OPTIONS_TTL)
    return result


@router.get("", response_model=list[ExamTimetableOut])
def list_timetable(
    academic_year_id: int | None = Query(default=None, gt=0),
    exam_id: int | None = Query(default=None, gt=0),
    classroom_id: int | None = Query(default=None, gt=0),
    section: str | None = Query(default=None, max_length=20),
    subject: str | None = Query(default=None, max_length=100),
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = _organization_id(current_user)
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "Start date must not be after end date")
    query = _entry_query(db, org_id)
    if academic_year_id:
        if db.query(AcademicSession.id).filter_by(id=academic_year_id, organization_id=org_id).first() is None:
            raise HTTPException(404, "Academic year not found")
        query = query.filter(AcademicSession.id == academic_year_id)
    if current_user.org_role != "admin":
        query = query.filter(Exam.is_published.is_(True))
    if exam_id:
        query = query.filter(Exam.id == exam_id)
    if classroom_id:
        query = query.filter(Classroom.id == classroom_id)
    if section:
        query = query.filter(Classroom.section.ilike(section.strip()))
    if subject:
        query = query.filter(Subject.name.ilike(f"%{subject.strip()}%"))
    if date_from:
        query = query.filter(ExamTimetableEntry.exam_date >= date_from)
    if date_to:
        query = query.filter(ExamTimetableEntry.exam_date <= date_to)
    rows = query.order_by(ExamTimetableEntry.exam_date, ExamTimetableEntry.start_time, Grade.display_order,
                          Classroom.section, Subject.name).limit(500).all()
    return [_serialize(row) for row in rows]


def _load_paper(db: Session, org_id: int, paper_id: int):
    row = db.query(ExamPaper, Exam, Term, Classroom, Subject).join(
        Exam, ExamPaper.exam_id == Exam.id
    ).join(Term, Exam.term_id == Term.id).join(
        Classroom, ExamPaper.classroom_id == Classroom.id
    ).join(Subject, ExamPaper.subject_id == Subject.id).filter(
        ExamPaper.id == paper_id, Exam.organization_id == org_id,
        Term.organization_id == org_id, Classroom.organization_id == org_id,
        Subject.organization_id == org_id,
    ).first()
    if not row:
        raise HTTPException(404, "Exam, class, or subject not found")
    if row[4].session_id != row[2].academic_year_id:
        raise HTTPException(409, "Subject and exam academic years do not match")
    return row


def _validate_entry(db: Session, org_id: int, payload: ExamTimetableWrite, exclude_id: int | None = None):
    # Serialize schedule writes per school so concurrent requests cannot pass
    # the same-class overlap check at the same time.
    db.query(Organization.id).filter(Organization.id == org_id).with_for_update().first()
    paper, exam, term, classroom, subject = _load_paper(db, org_id, payload.exam_paper_id)
    if exam.is_published or exam.is_locked:
        raise HTTPException(409, "Published or locked exams cannot be changed")
    if not exam.start_date <= payload.exam_date <= exam.end_date:
        raise HTTPException(422, "Exam date must be within the exam schedule dates")
    if payload.invigilator_member_id is not None:
        member = db.query(OrganizationMember).filter_by(
            id=payload.invigilator_member_id, organization_id=org_id, role="teacher"
        ).first()
        if member is None:
            raise HTTPException(422, "Select a teacher from this school as the invigilator")

    overlap = db.query(ExamTimetableEntry.id).join(ExamPaper, ExamTimetableEntry.exam_paper_id == ExamPaper.id).filter(
        ExamTimetableEntry.organization_id == org_id,
        ExamPaper.classroom_id == classroom.id,
        ExamTimetableEntry.exam_date == payload.exam_date,
        ExamTimetableEntry.start_time < payload.end_time,
        ExamTimetableEntry.end_time > payload.start_time,
    )
    if exclude_id:
        overlap = overlap.filter(ExamTimetableEntry.id != exclude_id)
    if overlap.first():
        raise HTTPException(409, "This class already has an exam during the selected time")
    duplicate = db.query(ExamTimetableEntry.id).filter_by(
        organization_id=org_id, exam_paper_id=paper.id
    )
    if exclude_id:
        duplicate = duplicate.filter(ExamTimetableEntry.id != exclude_id)
    if duplicate.first():
        raise HTTPException(409, "A timetable entry already exists for this exam, class, and subject")
    start = datetime.combine(payload.exam_date, payload.start_time)
    end = datetime.combine(payload.exam_date, payload.end_time)
    return paper, exam, classroom, int((end - start).total_seconds() // 60)


@router.post("", response_model=ExamTimetableOut, status_code=status.HTTP_201_CREATED)
def create_timetable_entry(
    payload: ExamTimetableWrite,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)
    org_id = _organization_id(current_user)
    paper, exam, classroom, duration = _validate_entry(db, org_id, payload)
    entry = ExamTimetableEntry(
        organization_id=org_id, exam_id=exam.id, exam_paper_id=paper.id,
        exam_date=payload.exam_date, start_time=payload.start_time, end_time=payload.end_time,
        duration_minutes=duration, room=payload.room.strip() if payload.room else None,
        invigilator_member_id=payload.invigilator_member_id,
        instructions=payload.instructions.strip() if payload.instructions else None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    row = _entry_query(db, org_id).filter(ExamTimetableEntry.id == entry.id).first()
    return _serialize(row)


@router.put("/{entry_id}", response_model=ExamTimetableOut)
def update_timetable_entry(
    entry_id: int,
    payload: ExamTimetableWrite,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)
    org_id = _organization_id(current_user)
    db.query(Organization.id).filter_by(id=org_id).with_for_update().first()
    entry = db.query(ExamTimetableEntry).filter_by(id=entry_id, organization_id=org_id).with_for_update().first()
    if not entry:
        raise HTTPException(404, "Timetable entry not found")
    current_exam = db.query(Exam).filter_by(id=entry.exam_id, organization_id=org_id).first()
    if current_exam is None:
        raise HTTPException(404, "Exam not found")
    if current_exam.is_published or current_exam.is_locked:
        raise HTTPException(409, "Published or locked exam timetable entries cannot be changed")
    paper, exam, classroom, duration = _validate_entry(db, org_id, payload, exclude_id=entry.id)
    entry.exam_id, entry.exam_paper_id = exam.id, paper.id
    entry.exam_date, entry.start_time, entry.end_time = payload.exam_date, payload.start_time, payload.end_time
    entry.duration_minutes = duration
    entry.room = payload.room.strip() if payload.room else None
    entry.invigilator_member_id = payload.invigilator_member_id
    entry.instructions = payload.instructions.strip() if payload.instructions else None
    db.commit()
    row = _entry_query(db, org_id).filter(ExamTimetableEntry.id == entry.id).first()
    return _serialize(row)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_timetable_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_admin(current_user)
    org_id = _organization_id(current_user)
    db.query(Organization.id).filter_by(id=org_id).with_for_update().first()
    row = _entry_query(db, org_id).filter(ExamTimetableEntry.id == entry_id).first()
    if row is None:
        raise HTTPException(404, "Timetable entry not found")
    if row[1].is_published or row[1].is_locked:
        raise HTTPException(409, "Published or locked exam timetable entries cannot be deleted")
    db.delete(row[0])
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
