from pydantic import BaseModel, Field
class ClassroomCreate(BaseModel):
    section: str = Field(min_length=1, max_length=5)
    capacity: int | None = Field(default=None, gt=0)

class ClassroomUpdate(BaseModel):
    section: str | None = Field(default=None, min_length=1, max_length=5)
    capacity: int | None = Field(default=None, gt=0)
    is_active: bool | None = None

class AssignTeacherRequest(BaseModel):
    teacher_id: int
