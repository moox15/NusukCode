from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class CodeCreate(BaseModel):
    code: str = Field(min_length=11, max_length=80)
    owner_label: str | None = Field(default=None, max_length=120)

class CodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    status: str
    shown_count: int
    copy_count: int
    report_count: int
    created_at: datetime

class ReportCreate(BaseModel):
    reason: str = Field(min_length=3, max_length=80)

class EventOut(BaseModel):
    ok: bool
    message: str

class AdminCodeStatus(BaseModel):
    status: Literal["active", "rejected", "disabled"]

class AdminReportStatus(BaseModel):
    status: Literal["reviewed", "dismissed"]

 
class CodeBulkCreate(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    owner_label: str | None = Field(default=None, max_length=120)

class CodeBulkResult(BaseModel):
    found: int
    accepted: int
    duplicates: int
    invalid: int
    submitted: list[CodeOut]
