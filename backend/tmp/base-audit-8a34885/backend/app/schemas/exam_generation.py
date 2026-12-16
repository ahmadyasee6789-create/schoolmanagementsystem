from datetime import date, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Priority = Literal["low", "medium", "high"]


class Rules(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    exams_per_day: int = Field(default=1, ge=1, le=8)
    start_time: time = time(9)
    exam_duration_minutes: int = Field(default=180, ge=1, le=720)
    break_minutes: int = Field(default=30, ge=0, le=240)
    avoid_friday: bool = True
    avoid_sunday: bool = True


class GenerateRequest(BaseModel):
    exam_id: int = Field(gt=0)
    class_id: int = Field(gt=0, description="Primary classroom section ID")
    section_ids: list[int] = Field(default_factory=list, max_length=30)
    start_date: date
    end_date: date | None = None
    subject_ids: list[int] | None = Field(default=None, max_length=200)
    priorities: dict[int, Priority] = Field(default_factory=dict, max_length=200)
    rules: Rules | None = None


class Slot(BaseModel):
    subject_id: int
    date: date
    start_time: time
    end_time: time


class SaveRequest(GenerateRequest):
    entries: list[Slot] = Field(min_length=1, max_length=200)
