from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class ResultCriteriaUpdate(BaseModel):
    pass_percentage: Decimal = Field(ge=0, le=100)
    promotion_percentage: Decimal | None = Field(default=None, ge=0, le=100)
    allowed_failed_subjects: int = Field(default=0, ge=0)
    require_compulsory_subjects_pass: bool = True


class ResultCriteriaResponse(ResultCriteriaUpdate):
    id: int
    tenant_id: int
    pass_percentage: float
    promotion_percentage: float | None
    model_config = ConfigDict(from_attributes=True)
