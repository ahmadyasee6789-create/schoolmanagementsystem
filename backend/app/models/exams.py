from app.db.base import Base
from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Float, ForeignKey, ForeignKeyConstraint, Index, Integer, String, Date, Time, UniqueConstraint, JSON, func
from sqlalchemy.orm import relationship
class Term(Base):
    __tablename__ = "terms"
    id = Column(Integer,primary_key=True,index=True)
    name=Column(String,nullable=False)
    academic_year_id=Column(Integer,ForeignKey("academic_sessions.id"),nullable=False)
    organization_id=Column(Integer,ForeignKey("organizations.id"),nullable=False)
    organization=relationship("Organization",back_populates="terms")
    academic_year=relationship("AcademicSession",back_populates="terms")
    exams=relationship("Exam",back_populates="term")
    __table_args__=(
    UniqueConstraint("academic_year_id", "name", "organization_id"),
)
class Exam(Base):
    __tablename__ = "exams"
    __table_args__ = (UniqueConstraint("id", "organization_id", name="uq_exam_snapshot_owner"),)

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    weightage = Column(Float,nullable=False, default=0.0)  # e.g. 0.4 for 40% of final grade
    is_published = Column(Boolean, default=False)
    is_locked = Column(Boolean, default=False)
    grade_scale_snapshot = Column(JSON, nullable=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    term_id = Column(Integer, ForeignKey("terms.id"), nullable=False)

    organization = relationship("Organization", back_populates="exams")
    term = relationship("Term", back_populates="exams")
    exam_papers = relationship("ExamPaper", back_populates="exam")


class ExamGradeScaleAudit(Base):
    __tablename__ = "exam_grade_scale_audit"
    id = Column(Integer, primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    exam_id = Column(Integer, nullable=False)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    reason = Column(String(1000), nullable=False)
    before_scale = Column(JSON, nullable=False)
    after_scale = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (ForeignKeyConstraint(["exam_id", "organization_id"], ["exams.id", "exams.organization_id"], ondelete="RESTRICT"),)

class Subject(Base):
    __tablename__="subjects"
    id=Column(Integer, primary_key=True, index=True)
    name=Column(String, nullable=False)
    code=Column(String(50), nullable=True)
    timetable_priority = Column(String(6), nullable=False, server_default="medium")
    is_compulsory=Column(Boolean, nullable=False, default=False, server_default="false")
    organization_id=Column(Integer, ForeignKey("organizations.id"), nullable=False)
    session_id=Column(Integer,ForeignKey("academic_sessions.id"),nullable=False)
    organization = relationship("Organization", back_populates="subjects")
    class_subjects = relationship("ClassSubject", back_populates="subject")
    exam_papers = relationship("ExamPaper", back_populates="subject")
    session=relationship("AcademicSession",back_populates="subject")

class ClassSubject(Base):
    __tablename__="class_subjects"
    id=Column(Integer,primary_key=True,index=True)
    classroom_id=Column(Integer, ForeignKey("classrooms.id"), nullable=False)
    subject_id=Column(Integer, ForeignKey("subjects.id"), nullable=False)
    subject=relationship("Subject", back_populates="class_subjects")
    teacher_member_id = Column(
    Integer,
    ForeignKey("organization_members.id"),
    nullable=True
)

    teacher = relationship("OrganizationMember", back_populates="class_subjects")
    classroom=relationship("Classroom",back_populates="class_subjects")
    __table_args__ = (
    UniqueConstraint("classroom_id", "subject_id", name="uq_class_subject"),
)
class ExamPaper(Base):
    __tablename__ = "exam_papers"

    id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("exams.id"))
    classroom_id = Column(Integer, ForeignKey("classrooms.id"))
    subject_id = Column(Integer, ForeignKey("subjects.id"))

    total_marks = Column(Integer)
    pass_marks = Column(Integer)
    classroom = relationship("Classroom", back_populates="exam_papers")
    exam = relationship("Exam", back_populates="exam_papers")
    subject = relationship("Subject", back_populates="exam_papers")
    results = relationship("ExamResult", back_populates="exam_paper")
    __table_args__ = (
    UniqueConstraint("exam_id", "classroom_id", "subject_id", name="unique_exam_paper"),
    UniqueConstraint("id", "exam_id", name="uq_exam_paper_id_exam"),
)


class ExamTimetableEntry(Base):
    __tablename__ = "exam_timetable_entries"

    id = Column(Integer, primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False)
    exam_id = Column(Integer, nullable=False)
    exam_paper_id = Column(Integer, nullable=False)
    exam_date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    room = Column(String(120), nullable=True)
    invigilator_member_id = Column(Integer, nullable=True)
    instructions = Column(String(2000), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        ForeignKeyConstraint(["exam_id", "organization_id"], ["exams.id", "exams.organization_id"],
                             name="fk_timetable_exam_owner", ondelete="RESTRICT"),
        ForeignKeyConstraint(["exam_paper_id", "exam_id"], ["exam_papers.id", "exam_papers.exam_id"],
                             name="fk_timetable_paper_exam", ondelete="RESTRICT"),
        ForeignKeyConstraint(["invigilator_member_id", "organization_id"],
                             ["organization_members.id", "organization_members.organization_id"],
                             name="fk_timetable_invigilator_owner", ondelete="RESTRICT"),
        UniqueConstraint("exam_paper_id", name="uq_timetable_entry_paper"),
        CheckConstraint("end_time > start_time", name="ck_timetable_time_order"),
        CheckConstraint("duration_minutes > 0", name="ck_timetable_duration_positive"),
        Index("ix_timetable_org_exam_date", "organization_id", "exam_date", "start_time"),
    )
class ExamResult(Base):
    __tablename__ = "exam_results"

    id = Column(Integer, primary_key=True, index=True)
    exam_paper_id = Column(Integer, ForeignKey("exam_papers.id"))
    student_enrollment_id = Column(Integer, ForeignKey("student_enrollments.id"), nullable=False)
    obtained_marks = Column(Integer)

    exam_paper = relationship("ExamPaper", back_populates="results")
    student_enrollment = relationship("StudentEnrollment", back_populates="exam_results")
    __table_args__ = (
    UniqueConstraint("exam_paper_id", "student_enrollment_id", name="unique_student_result"),
    Index("idx_exam_result_student", "student_enrollment_id"),
)
class GradeScale(Base):
    __tablename__ = "grade_scales"

    id = Column(Integer, primary_key=True)
    min_percentage = Column(Float, nullable=False)
    max_percentage = Column(Float, nullable=False)
    grade = Column(String, nullable=False)
    gpa = Column(Float, nullable=True)

    organization_id = Column(Integer, ForeignKey("organizations.id"))
    UniqueConstraint("organization_id", "min_percentage", "max_percentage")


class ExamGenerationRules(Base):
    __tablename__ = "exam_generation_rules"
    id = Column(Integer, primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, unique=True)
    exams_per_day = Column(Integer, nullable=False)
    start_time = Column(Time, nullable=False)
    exam_duration_minutes = Column(Integer, nullable=False)
    break_minutes = Column(Integer, nullable=False)
    avoid_friday = Column(Boolean, nullable=False)
    avoid_sunday = Column(Boolean, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class SchoolHoliday(Base):
    __tablename__ = "school_holidays"
    id = Column(Integer, primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    day = Column(Date, nullable=False)
    __table_args__ = (UniqueConstraint("organization_id", "day", name="uq_school_holiday_day"),)
