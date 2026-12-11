from datetime import time

from pydantic import BaseModel, Field


class PeriodInput(BaseModel):
    id: int | None = None
    name: str = Field(min_length=1, max_length=80)
    start_time: time
    end_time: time
    is_break: bool = False


class SettingsInput(BaseModel):
    working_days: set[int] = Field(min_length=1, max_length=7)
    periods: list[PeriodInput] = Field(max_length=24)


class Load(BaseModel):
    subject_id: int
    teacher_id: int
    periods_per_week: int = Field(ge=1, le=168)


class Lesson(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    period_id: int
    subject_id: int
    teacher_id: int


class ScheduleInput(BaseModel):
    classroom_id: int
    loads: list[Load] = Field(min_length=1, max_length=60)
    allow_consecutive: bool = False


class ScheduleSave(ScheduleInput):
    entries: list[Lesson] = Field(max_length=168)
    generated: bool = False
