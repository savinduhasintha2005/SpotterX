"""Dashboard response schemas matching the SpotterX frontend contract."""

from datetime import date
from typing import Any

from pydantic import BaseModel, Field


class ChartPoint(BaseModel):
    label: str
    value: float
    date: str | None = None


class RecentPaymentItem(BaseModel):
    id: int
    member_id: int
    member_name: str
    member_avatar_seed: str = ""
    amount: float
    paid_on: date
    period_start: date
    period_end: date
    method: str
    reference: str = ""
    receipt_number: str


class UpcomingWorkoutItem(BaseModel):
    id: int
    member_id: int
    member_name: str
    member_avatar_seed: str = ""
    coach_name: str
    title: str
    category: str
    scheduled_date: date
    duration_minutes: int
    notes: str = ""
    exercises: list[dict[str, Any]] = Field(default_factory=list)
    completed_sets: list[dict[str, Any]] = Field(default_factory=list)
    total_sets: int = 0
    completion_percent: int = 0
    completed: bool = False


class DashboardResponse(BaseModel):
    """Unified role-scoped dashboard payload consumed by GET /api/v1/dashboard."""

    member_profile: dict[str, Any] | None = None
    metrics: dict[str, float | int] = Field(default_factory=dict)
    weekly_attendance: list[ChartPoint] = Field(default_factory=list)
    revenue_history: list[ChartPoint] = Field(default_factory=list)
    recent_payments: list[RecentPaymentItem] = Field(default_factory=list)
    recent_members: list[dict[str, Any]] = Field(default_factory=list)
    upcoming_workouts: list[UpcomingWorkoutItem] = Field(default_factory=list)
