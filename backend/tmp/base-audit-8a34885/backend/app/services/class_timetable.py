from collections import Counter
from fastapi import HTTPException

from app.models.class_timetable import ClassTimetable, Period, SubjectWeeklyLoad, TimetableSettings
from app.models.classroom import Classroom
from app.models.exams import ClassSubject, Subject
from app.models.users import Organization, OrganizationMember, User


def lock_school(db, org):
    db.query(Organization.id).filter_by(id=org).with_for_update().one()


def periods_for(db, org):
    return db.query(Period).filter_by(organization_id=org).order_by(Period.sort_order, Period.id).all()


def working_days(db, org):
    row = db.get(TimetableSettings, org)
    return row.working_days if row else list(range(6))


def teachers_for(db, org):
    return db.query(OrganizationMember, User).join(User).filter(
        OrganizationMember.organization_id == org, OrganizationMember.role == "teacher",
        User.is_active.is_(True),
    ).all()


def build_schedule(db, org, payload, *, generate=False, save=False):
    if save:
        lock_school(db, org)
    classroom = db.query(Classroom).filter_by(id=payload.classroom_id, organization_id=org, is_active=True).first()
    if classroom is None:
        raise HTTPException(404, "Active classroom not found")
    assignments = dict(db.query(ClassSubject.subject_id, ClassSubject).join(Subject).filter(
        ClassSubject.classroom_id == classroom.id, Subject.organization_id == org,
        Subject.session_id == classroom.academic_year_id,
    ).all())
    loads = {load.subject_id: load for load in payload.loads}
    teachers = {member.id for member, _ in teachers_for(db, org)}
    if len(loads) != len(payload.loads) or set(loads) != set(assignments):
        raise HTTPException(422, "Enter a weekly load for every assigned subject exactly once")
    if any(load.teacher_id not in teachers for load in loads.values()):
        raise HTTPException(422, "Select an active teacher for every subject")

    days = working_days(db, org)
    periods = periods_for(db, org)
    chronological = sorted(periods, key=lambda period: period.start_time)
    position = {period.id: index for index, period in enumerate(chronological)}
    slots = [(day, period.id) for day in days for period in periods if not period.is_break]
    occupied = set(db.query(ClassTimetable.teacher_id, ClassTimetable.day_of_week, ClassTimetable.period_id)
                   .join(Classroom).filter(ClassTimetable.organization_id == org, Classroom.organization_id == org,
                       Classroom.academic_year_id == classroom.academic_year_id,
                       ClassTimetable.classroom_id != classroom.id).all())
    if sum(load.periods_per_week for load in loads.values()) > len(slots):
        raise HTTPException(409, "Weekly subject loads exceed teaching slots")
    slots = set(slots)
    placed = {}
    remaining = {key: load.periods_per_week for key, load in loads.items()}
    daily = Counter()
    by_position = {}

    def fits(key, slot):
        day, period = slot
        if (loads[key].teacher_id, day, period) in occupied:
            return False
        index = position[period]
        return payload.allow_consecutive or all(
            by_position.get((day, neighbor)) != key for neighbor in (index - 1, index + 1)
        )

    def place(key, slot):
        placed[slot] = key
        by_position[(slot[0], position[slot[1]])] = key
        remaining[key] -= 1
        daily[(key, slot[0])] += 1

    if generate:
        major = {subject.id for subject in db.query(Subject).filter(
            Subject.organization_id == org, Subject.id.in_(loads), Subject.timetable_priority == "high"
        )}
        steps = 0

        def search():
            nonlocal steps
            if not any(remaining.values()):
                return True
            steps += 1
            if steps > 3000:
                return False
            choices = {key: [slot for slot in slots - placed.keys() if fits(key, slot)]
                       for key, count in remaining.items() if count}
            if any(len(values) < remaining[key] for key, values in choices.items()):
                return False
            key = min(choices, key=lambda key: (len(choices[key]) - remaining[key], key not in major, key))
            for slot in sorted(choices[key], key=lambda slot: (
                daily[(key, slot[0])], position[slot[1]] if key in major else 0, slot[0], position[slot[1]]
            )):
                place(key, slot)
                if search():
                    return True
                del placed[slot]
                del by_position[(slot[0], position[slot[1]])]
                remaining[key] += 1
                daily[(key, slot[0])] -= 1
                if steps > 3000:
                    break
            return False

        if not search():
            raise HTTPException(409, "No timetable found within the search limit. Review loads or add teaching slots.")
    else:
        for lesson in payload.entries:
            key = lesson.subject_id
            slot = (lesson.day_of_week, lesson.period_id)
            if (key not in loads or loads[key].teacher_id != lesson.teacher_id or slot not in slots
                    or slot in placed or not fits(key, slot)):
                raise HTTPException(409, "A lesson has an invalid slot, teacher conflict, or consecutive subject")
            place(key, slot)
        if any(remaining.values()):
            raise HTTPException(422, "The timetable must match every weekly subject load")

    rows = [dict(day_of_week=day, period_id=period, subject_id=key, teacher_id=loads[key].teacher_id)
            for (day, period), key in sorted(placed.items(), key=lambda item: (item[0][0], position[item[0][1]]))]
    if save:
        db.query(ClassTimetable).filter_by(organization_id=org, classroom_id=classroom.id).delete()
        db.query(SubjectWeeklyLoad).filter_by(organization_id=org, classroom_id=classroom.id).delete()
        for key, load in loads.items():
            assignments[key].teacher_member_id = load.teacher_id
            db.add(SubjectWeeklyLoad(organization_id=org, classroom_id=classroom.id,
                                     subject_id=key, periods_per_week=load.periods_per_week))
        for row in rows:
            db.add(ClassTimetable(organization_id=org, classroom_id=classroom.id, generated=payload.generated, **row))
        db.commit()
    return {"entries": rows}
