"""Universal AI Care Journey API endpoints (/api/v1/care-journeys)."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.user import User
from backend.app.schemas.care_journey_v1 import (
    CareJourneyCategoryCreate,
    CareJourneyCategoryOut,
    CareJourneyCheckInCreate,
    CareJourneyCheckInOut,
    CareJourneyCreateV1,
    CareJourneyDashboardOut,
    CareJourneyProgressOut,
    CareJourneyProgressResponse,
    CareJourneySummaryOut,
    CareJourneyTaskCreate,
    CareJourneyTaskOut,
    CareJourneyTaskUpdate,
    CareJourneyUpdateV1,
    CareJourneyV1Out,
    GeneratePlanRequest,
    GeneratePlanResponse,
)
from backend.app.services import care_journey_v1_service as svc

router = APIRouter(prefix="/api/v1/care-journeys", tags=["Universal AI Care Journeys"])


@router.get("/categories", response_model=list[CareJourneyCategoryOut])
def list_categories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cats = svc.ensure_default_categories(db)
    return [CareJourneyCategoryOut(**svc.serialize_category(c)) for c in cats]


@router.post("/categories", response_model=CareJourneyCategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CareJourneyCategoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cat = svc.create_category(db, payload)
    return CareJourneyCategoryOut(**svc.serialize_category(cat))


@router.get("/dashboard", response_model=CareJourneyDashboardOut)
def get_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CareJourneyDashboardOut(**svc.get_dashboard_stats(db, current_user.id))


@router.post("", response_model=CareJourneyV1Out, status_code=status.HTTP_201_CREATED)
def create_care_journey(
    payload: CareJourneyCreateV1,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.create_care_journey(db, current_user, payload)
    return CareJourneyV1Out(**svc.serialize_journey_v1(db, journey))


@router.get("", response_model=list[CareJourneyV1Out])
def list_care_journeys(
    category: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = svc.list_care_journeys(db, current_user.id, category=category, status_filter=status_filter)
    return [CareJourneyV1Out(**svc.serialize_journey_v1(db, j)) for j in rows]


@router.get("/{journey_id}", response_model=CareJourneyV1Out)
def get_care_journey(
    journey_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    return CareJourneyV1Out(**svc.serialize_journey_v1(db, journey))


@router.put("/{journey_id}", response_model=CareJourneyV1Out)
def update_care_journey(
    journey_id: int,
    payload: CareJourneyUpdateV1,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    updated = svc.update_care_journey(db, current_user, journey, payload)
    return CareJourneyV1Out(**svc.serialize_journey_v1(db, updated))


@router.delete("/{journey_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_care_journey(
    journey_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    svc.delete_care_journey(db, current_user, journey)


@router.post("/{journey_id}/generate-plan", response_model=GeneratePlanResponse)
def generate_plan(
    journey_id: int,
    payload: Optional[GeneratePlanRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = payload or GeneratePlanRequest()
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    updated, ai_gen, source, agents_used, notice = svc.generate_ai_care_plan(
        db,
        current_user,
        journey,
        regenerate=req.regenerate,
        allow_demo_fallback=req.allow_demo_fallback,
    )
    return GeneratePlanResponse(
        journey=CareJourneyV1Out(**svc.serialize_journey_v1(db, updated)),
        ai_generated=ai_gen,
        generation_source=source,
        agents_used=agents_used,
        notice=notice,
    )


@router.get("/{journey_id}/tasks", response_model=list[CareJourneyTaskOut])
def list_tasks(
    journey_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    data = svc.serialize_journey_v1(db, journey)
    return [CareJourneyTaskOut(**t) for t in data["tasks"]]


@router.post("/{journey_id}/tasks", response_model=CareJourneyTaskOut, status_code=status.HTTP_201_CREATED)
def add_task(
    journey_id: int,
    payload: CareJourneyTaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    task = svc.add_task(db, current_user, journey, payload)
    data = svc.serialize_journey_v1(db, journey)
    match = next(t for t in data["tasks"] if t["id"] == task.id)
    return CareJourneyTaskOut(**match)


@router.patch("/{journey_id}/tasks/{task_id}", response_model=CareJourneyTaskOut)
def update_task(
    journey_id: int,
    task_id: int,
    payload: CareJourneyTaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    task = svc.update_task(db, current_user, journey, task_id, payload)
    data = svc.serialize_journey_v1(db, journey)
    match = next(t for t in data["tasks"] if t["id"] == task.id)
    return CareJourneyTaskOut(**match)


@router.delete("/{journey_id}/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    journey_id: int,
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    svc.delete_task(db, current_user, journey, task_id)


@router.get("/{journey_id}/progress", response_model=CareJourneyProgressResponse)
def get_progress(
    journey_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    data = svc.serialize_journey_v1(db, journey)
    counts = data["task_counts"]
    return CareJourneyProgressResponse(
        journey_id=journey.id,
        progress_percentage=data["progress_percentage"],
        total_tasks=counts["total"],
        completed_tasks=counts["completed"],
        pending_tasks=counts["pending"],
        missed_tasks=counts["missed"],
        skipped_tasks=counts["skipped"],
        history=[CareJourneyProgressOut(**p) for p in data["progress_history"]],
    )


@router.post("/{journey_id}/check-ins", response_model=CareJourneyCheckInOut, status_code=status.HTTP_201_CREATED)
def create_checkin(
    journey_id: int,
    payload: CareJourneyCheckInCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    checkin = svc.save_check_in(db, current_user, journey, payload)
    return CareJourneyCheckInOut(
        id=checkin.id,
        journey_id=checkin.journey_id,
        mood_score=checkin.mood_score,
        energy_level=checkin.energy_level,
        status_label=checkin.status_label,
        notes=checkin.notes,
        feedback=checkin.feedback,
        ai_response=checkin.ai_response,
        checked_in_at=checkin.checked_in_at,
    )


@router.get("/{journey_id}/summary", response_model=CareJourneySummaryOut)
def get_summary(
    journey_id: int,
    refresh: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    journey = svc.get_care_journey(db, current_user.id, journey_id)
    return CareJourneySummaryOut(**svc.get_or_generate_summary(db, current_user, journey, refresh=refresh))
