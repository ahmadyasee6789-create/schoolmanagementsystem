from datetime import date, time
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ExamTimetableWrite(BaseModel):
    exam_paper_id: int = Field(gt=0)
    exam_date: date
    start_time: time
    end_time: time
    room: Optional[str] = Field(default=None, max_length=120)
    invigilator_member_id: Optional[int] = Field(default=None, gt=0)
    instructions: Optional[str] = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def validate_time_window(self):
        if any(t.tzinfo is not None or t.second or t.microsecond for t in (self.start_time, self.end_time)):
            raise ValueError("Use local school times with minute precision")
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")
        return self


class ExamTimetableOut(BaseModel):
    id: int
    exam_id: int
    exam_paper_id: int
    exam_name: str
    exam_published: bool
    academic_year_id: int
    academic_year: str
    classroom_id: int
    classroom_name: str
    section: str
    subject_id: int
    subject_name: str
    exam_date: date
    start_time: time
    end_time: time
    duration_minutes: int
    room: Optional[str] = None
    invigilator_member_id: Optional[int] = None
    invigilator_name: Optional[str] = None
    instructions: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class TimetableOptions(BaseModel):
    academic_years: list[dict]
    selected_academic_year_id: Optional[int]
    exams: list[dict]
    exam_papers: list[dict]
