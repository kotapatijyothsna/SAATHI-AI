"""Medication and MedicationReminder Pydantic schemas."""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

MedicationFrequency = Literal[
    "once_daily",
    "twice_daily",
    "three_times_daily",
    "weekly",
    "as_needed",
]


class MedicationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    tablets_per_dose: int = Field(default=1, ge=1, le=50)
    dosage_instructions: str = Field(..., min_length=1, max_length=1000)
    scheduled_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    frequency: MedicationFrequency = "once_daily"
    start_date: date
    end_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class MedicationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    tablets_per_dose: Optional[int] = Field(default=None, ge=1, le=50)
    dosage_instructions: Optional[str] = Field(default=None, min_length=1, max_length=1000)
    scheduled_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    frequency: Optional[MedicationFrequency] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=1000)
    is_active: Optional[bool] = None


class MedicationOut(BaseModel):
    id: int
    user_id: int
    name: str
    tablets_per_dose: int
    dosage_instructions: str
    scheduled_time: str
    frequency: str
    start_date: date
    end_date: Optional[date] = None
    notes: Optional[str] = None
    is_active: bool
    safety_notice: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MedicationReminderOut(BaseModel):
    id: int
    user_id: int
    medication_id: int
    medication_name: str = ""
    tablets_per_dose: int = 1
    dosage_instructions: str = ""
    scheduled_at: datetime
    status: str
    completed_at: Optional[datetime] = None
    notified: bool
    created_at: datetime

    model_config = {"from_attributes": True}
