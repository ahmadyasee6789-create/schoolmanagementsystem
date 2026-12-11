from sqlalchemy import Boolean, Column, ForeignKey, Integer, JSON, String, Time, UniqueConstraint

from app.db.base import Base


class TimetableSettings(Base):
    __tablename__ = "class_timetable_settings"
    organization_id = Column(Integer, ForeignKey("organizations.id"), primary_key=True)
    working_days = Column(JSON, nullable=False)


class Period(Base):
    __tablename__ = "periods"
    id = Column(Integer, primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    name = Column(String(80), nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    sort_order = Column(Integer, nullable=False)
    is_break = Column(Boolean, nullable=False)


class SubjectWeeklyLoad(Base):
    __tablename__ = "subject_weekly_load"
    organization_id = Column(Integer, ForeignKey("organizations.id"), primary_key=True)
    classroom_id = Column(Integer, ForeignKey("classrooms.id"), primary_key=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"), primary_key=True)
    periods_per_week = Column(Integer, nullable=False)


class ClassTimetable(Base):
    __tablename__ = "class_timetables"
    id = Column(Integer, primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    classroom_id = Column(Integer, ForeignKey("classrooms.id"), nullable=False)
    day_of_week = Column(Integer, nullable=False)
    period_id = Column(Integer, ForeignKey("periods.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("organization_members.id"), nullable=False)
    generated = Column(Boolean, nullable=False)
    __table_args__ = (UniqueConstraint("classroom_id", "day_of_week", "period_id", name="uq_class_timetable_slot"),)
