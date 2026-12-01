"""
models.py – Pydantic request / response schemas.
No ORM: raw sqlite3 rows are converted to dicts and validated here.
"""
from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


# ──────────────────────────── AUTH ────────────────────────────

class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    created_at: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ──────────────────────────── COMPLAINTS ──────────────────────

class ComplaintCreate(BaseModel):
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    address: Optional[str] = Field(None, max_length=500)
    authority: Optional[str] = Field(None, max_length=200)
    description: Optional[str] = Field(None, max_length=2000)
    detection_count: int = Field(0, ge=0)
    detection_data: Optional[dict[str, Any]] = None
    severity: str = Field("low", pattern="^(low|medium|high)$")

    @field_validator("latitude", "longitude", mode="before")
    @classmethod
    def allow_none(cls, v):
        return v


class ComplaintOut(BaseModel):
    id: int
    complaint_number: str
    user_id: int
    citizen_name: Optional[str] = None
    citizen_email: Optional[str] = None
    image_path: Optional[str]
    image_url: Optional[str] = None
    latitude: Optional[float]
    longitude: Optional[float]
    address: Optional[str]
    authority: Optional[str]
    description: Optional[str]
    detection_count: int
    detection_data: Any
    severity: str
    status: str
    created_at: str
    updated_at: str
    admin_notes: Optional[str]


class ComplaintEvidenceOut(BaseModel):
    id: Optional[int] = None
    image_url: str
    uploaded_at: str
    is_initial: bool = False


class NearbyComplaintsOut(BaseModel):
    radius_m: int
    count: int
    severity_counts: dict[str, int]


class StatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(SUBMITTED|ACKNOWLEDGED|IN_PROGRESS|RESOLVED|REJECTED)$")
    admin_notes: Optional[str] = Field(None, max_length=2000)
