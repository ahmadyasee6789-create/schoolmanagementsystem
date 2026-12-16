"""Schedule shared section sittings and validate the entire batch before saving."""
import json
import os
from collections import Counter
from datetime import date, time, timedelta

from fastapi import HTTPException

from app.models.academic_session import AcademicSession
from app.models.classroom import Classroom, Grade
from app.models.exams import Exam, ExamGenerationRules, ExamPaper, ExamTimetableEntry, SchoolHoliday, Subject, Term
from app.models.users import Organization
from app.schemas.exam_generation import Rules, Slot


def minutes(value):
    if value.tzinfo is not None or value.second or value.microsecond:
        raise HTTPException(422, "Use local exam times with minute precision")
    return 60 * value.hour + value.minute


def rules_for(db, org_id):
    row = db.query(ExamGenerationRules).filter_by(organization_id=org_id).first()
    return Rules.model_validate(row) if row else Rules()


def calendar_for(db, org_id):
    holidays = {day for day, in db.query(SchoolHoliday.day).filter_by(organization_id=org_id)}
    weekdays = set()
    try:
        config = json.loads(os.getenv("SCHOOL_CALENDAR_CONFIG", "{}")).get(str(org_id), {})
        holidays.update(date.fromisoformat(day) for day in config.get("holidays", []))
        weekdays.update(config.get("non_school_weekdays", []))
    except (AttributeError, TypeError, ValueError):
        raise HTTPException(409, "Correct the school calendar configuration before scheduling")
    return holidays, weekdays


def generate_exam_timetable(db, org_id, request, *, save=False):
    if save:
        db.query(Organization.id).filter_by(id=org_id).with_for_update().one()
    exam_query = db.query(Exam, AcademicSession).join(
        Term, Exam.term_id == Term.id
    ).join(AcademicSession, Term.academic_year_id == AcademicSession.id).filter(
        Exam.id == request.exam_id, Exam.organization_id == org_id,
        Term.organization_id == org_id, AcademicSession.organization_id == org_id,
    )
    found = (exam_query.with_for_update(of=Exam) if save else exam_query).first()
    if not found:
        raise HTTPException(404, "Exam not found")
    exam, year = found
    if exam.is_locked or exam.is_published:
        raise HTTPException(409, "Choose a draft exam")
    start = request.start_date
    end = request.end_date or min(exam.end_date, year.end_date)
    if not max(year.start_date, exam.start_date) <= start <= end <= min(year.end_date, exam.end_date):
        raise HTTPException(422, "Choose dates inside both the exam and academic year")

    section_ids = {request.class_id, *request.section_ids}
    classrooms = db.query(Classroom).join(Grade).filter(
        Classroom.id.in_(section_ids), Classroom.organization_id == org_id,
        Classroom.academic_year_id == year.id, Classroom.is_active.is_(True),
        Grade.organization_id == org_id,
    ).all()
    if len(classrooms) != len(section_ids) or len({room.grade_id for room in classrooms}) != 1:
        raise HTTPException(422, "Select active sections from one grade and academic year")

    papers = {}
    subjects = {}
    for paper, subject in db.query(ExamPaper, Subject).join(Subject).filter(
        ExamPaper.exam_id == exam.id, ExamPaper.classroom_id.in_(section_ids),
        Subject.organization_id == org_id, Subject.session_id == year.id,
    ).all():
        papers.setdefault(subject.id, {})[paper.classroom_id] = paper.id
        subjects[subject.id] = subject
    ids = list(subjects) if request.subject_ids is None else request.subject_ids
    if not ids or len(ids) != len(set(ids)) or len(ids) > 200:
        raise HTTPException(422, "Select between 1 and 200 distinct subjects")
    if any(set(papers.get(key, {})) != section_ids for key in ids):
        raise HTTPException(422, "Every selected subject must have an exam paper in each selected section")
    if set(request.priorities) - set(ids):
        raise HTTPException(422, "Priority overrides must refer to selected subjects")

    rules = request.rules or rules_for(db, org_id)
    opening = minutes(rules.start_time)
    stride = rules.exam_duration_minutes + rules.break_minutes
    if opening + (rules.exams_per_day - 1) * stride + rules.exam_duration_minutes >= 1440:
        raise HTTPException(422, "The configured exam slots must finish before midnight")

    holidays, weekdays = calendar_for(db, org_id)
    if rules.avoid_friday:
        weekdays.add(4)
    if rules.avoid_sunday:
        weekdays.add(6)

    occupied = {}
    chosen_papers = {paper for key in ids for paper in papers[key].values()}
    existing = db.query(ExamTimetableEntry, ExamPaper.classroom_id).join(
        ExamPaper, ExamTimetableEntry.exam_paper_id == ExamPaper.id
    ).filter(
        ExamTimetableEntry.organization_id == org_id, ExamPaper.classroom_id.in_(section_ids),
    ).all()
    for row, room_id in existing:
        if row.exam_paper_id in chosen_papers:
            raise HTTPException(409, "A selected paper already has a timetable entry")
        occupied.setdefault((room_id, row.exam_date), []).append((minutes(row.start_time), minutes(row.end_time)))

    def available(day, begin, finish):
        if not start <= day <= end or day.weekday() in weekdays or day in holidays:
            return False
        for room in section_ids:
            periods = occupied.get((room, day), [])
            if len(periods) >= rules.exams_per_day:
                return False
            if any(begin < close + rules.break_minutes and finish + rules.break_minutes > opens
                   for opens, close in periods):
                return False
        return True

    def reserve(slot):
        begin, finish = minutes(slot.start_time), minutes(slot.end_time)
        if begin >= finish or not available(slot.date, begin, finish):
            raise HTTPException(409, "An entry conflicts with another exam, a closed day, or the allowed date range")
        for room in section_ids:
            occupied.setdefault((room, slot.date), []).append((begin, finish))

    high = {key for key in ids if request.priorities.get(key, subjects[key].timetable_priority) == "high"}
    if save:
        slots = sorted(request.entries, key=lambda slot: (slot.date, slot.start_time))
        if Counter(slot.subject_id for slot in slots) != Counter(ids):
            raise HTTPException(422, "The preview must contain each selected subject exactly once")
        for slot in slots:
            reserve(slot)
    else:
        order = sorted(ids, key=lambda key: (0 if key in high else
                       1 if request.priorities.get(key, subjects[key].timetable_priority) == "medium" else 2,
                       subjects[key].name.casefold(), key))
        existing_periods = {key: periods[:] for key, periods in occupied.items()}

        def place_subjects(gap_days):
            slots = []
            last_major = None
            for key in order:
                first_day = start if key not in high or last_major is None else last_major + timedelta(days=gap_days)
                for offset in range(max(0, (end - first_day).days + 1)):
                    day = first_day + timedelta(days=offset)
                    for index in range(rules.exams_per_day):
                        begin = opening + index * stride
                        finish = begin + rules.exam_duration_minutes
                        if available(day, begin, finish):
                            slot = Slot(subject_id=key, date=day, start_time=time(*divmod(begin, 60)),
                                        end_time=time(*divmod(finish, 60)))
                            reserve(slot)
                            slots.append(slot)
                            if key in high:
                                last_major = day
                            break
                    else:
                        continue
                    break
                else:
                    return None
            return slots

        slots = place_subjects(3)
        if slots is None:
            occupied.clear()
            occupied.update(existing_periods)
            slots = place_subjects(2)
        if slots is None:
            raise HTTPException(409, "Too few available slots. Extend the date range or adjust the rules")

    major_days = sorted(slot.date for slot in slots if slot.subject_id in high)
    gaps = [(right - left).days for left, right in zip(major_days, major_days[1:])]
    if any(gap < 2 for gap in gaps):
        raise HTTPException(422, "High priority subjects need at least one full day between sittings")
    daily = Counter(slot.date for slot in slots)
    penalty = sum(6 for gap in gaps if gap == 2) + sum((count - 1) * 4 for count in daily.values())
    slots.sort(key=lambda slot: (slot.date, slot.start_time))
    if save:
        stored = db.query(ExamGenerationRules).filter_by(organization_id=org_id).first()
        if stored is None:
            stored = ExamGenerationRules(organization_id=org_id)
            db.add(stored)
        for name, value in rules.model_dump().items():
            setattr(stored, name, value)
        for key, priority in request.priorities.items():
            subjects[key].timetable_priority = priority
        for slot in slots:
            for paper_id in papers[slot.subject_id].values():
                db.add(ExamTimetableEntry(
                    organization_id=org_id, exam_id=exam.id, exam_paper_id=paper_id,
                    exam_date=slot.date, start_time=slot.start_time, end_time=slot.end_time,
                    duration_minutes=minutes(slot.end_time) - minutes(slot.start_time),
                ))
        db.commit()
    return {"generated": True, "saved": save, "score": max(0, 100 - penalty),
            "entries": [{**slot.model_dump(), "subject": subjects[slot.subject_id].name} for slot in slots]}
