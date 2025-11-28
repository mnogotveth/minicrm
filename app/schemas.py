from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class OperatorBase(BaseModel):
    name: str
    load_limit: int = Field(ge=0, default=10)
    is_active: bool = True


class OperatorCreate(BaseModel):
    name: str
    load_limit: int = Field(default=10, ge=0)
    is_active: bool = True


class OperatorUpdate(BaseModel):
    name: Optional[str]
    load_limit: Optional[int] = Field(default=None, ge=0)
    is_active: Optional[bool]


class OperatorSummary(BaseModel):
    id: int
    name: str

    class Config:
        orm_mode = True


class OperatorRead(OperatorBase):
    id: int
    created_at: datetime

    class Config:
        orm_mode = True


class SourceCreate(BaseModel):
    name: str
    description: Optional[str]


class SourceWeightRead(BaseModel):
    operator: OperatorSummary
    weight: int

    class Config:
        orm_mode = True


class SourceRead(BaseModel):
    id: int
    name: str
    description: Optional[str]
    operator_weights: list[SourceWeightRead]

    class Config:
        orm_mode = True


class WeightAssignment(BaseModel):
    operator_id: int
    weight: int = Field(gt=0)


class LeadCreate(BaseModel):
    external_id: str
    name: Optional[str]


class LeadRead(BaseModel):
    id: int
    external_id: str
    name: Optional[str]
    created_at: datetime

    class Config:
        orm_mode = True


class LeadWithContacts(LeadRead):
    contacts: list["ContactRead"]


class ContactCreate(BaseModel):
    lead_external_id: str
    lead_name: Optional[str]
    source_id: int
    message: Optional[str]
    extra_data: Optional[str]


class ContactUpdate(BaseModel):
    is_active: Optional[bool]


class ContactRead(BaseModel):
    id: int
    message: Optional[str]
    extra_data: Optional[str]
    is_active: bool
    created_at: datetime
    lead: LeadRead
    source: SourceRead
    operator: Optional[OperatorRead]

    class Config:
        orm_mode = True


LeadWithContacts.update_forward_refs()
