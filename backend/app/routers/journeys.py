"""Care Journey Orchestrator endpoints.

Permission model (deterministic, enforced here — never by the LLM):
  view        -> read journeys, candidates, workload; accept/decline a step offered to *you*
  coordinate  -> create journeys, offer steps, submit to provider, mark done/failed/skipped, propose reschedule, cancel
  approve     -> approve/reject a step, apply/reject a plan-update proposal
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.journey import JourneyChangeProposal
from backend.app.models.user import User
from backend.app.schemas.journey import (
    CandidateOut,
    JourneyCreate,
    JourneyIntentOut,
    JourneyOut,
    JourneyUnderstandRequest,
    ProposalDecision,
    RescheduleRequest,
    StepActionRequest,
    WorkloadOut,
)
from backend.app.services import family_service, journey_service
from backend.app.services.journey_intent import understand_request

router = APIRouter(prefix="/api/journeys", tags=["Care Journey Orchestrator"])

ACTION_PERMISSION = {
    "approve": "approve",
    "reject": "approve",
    "accept": "view",
    "decline": "view",
}


def _access(db: Session, user: User, owner_user_id: Optional[int], action: str):
    return family_service.require_family_access(db, user, owner_user_id or user.id, "tasks", action)


@router.post("/understand", response_model=JourneyIntentOut)
def understand(
    payload: JourneyUnderstandRequest,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Read back what SAATHI understood and ask for anything missing. Saves nothing."""
    owner, _, _ = _access(db, current_user, owner_user_id, "coordinate")
    tz_name = owner.profile.timezone if owner.profile and owner.profile.timezone else "Asia/Kolkata"
    return understand_request(payload.request_text, tz_name, payload.language)


@router.post("", response_model=JourneyOut, status_code=status.HTTP_201_CREATED)
def create_journey(
    payload: JourneyCreate,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owner, role, _ = _access(db, current_user, owner_user_id, "coordinate")
    journey = journey_service.create_journey(db, owner, current_user, role, payload)
    return JourneyOut(**journey_service.serialize_journey(db, journey))


@router.get("", response_model=list[JourneyOut])
def list_journeys(
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owner, _, _ = _access(db, current_user, owner_user_id, "view")
    return [JourneyOut(**journey_service.serialize_journey(db, j)) for j in journey_service.list_journeys(db, owner.id)]


@router.get("/workload", response_model=list[WorkloadOut])
def family_workload(
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fair-distribution board: who has been offered, accepted, completed or declined journey steps."""
    owner, _, _ = _access(db, current_user, owner_user_id, "view")
    return journey_service.workload_board(db, owner.id)


@router.get("/{journey_id}", response_model=JourneyOut)
def get_journey(
    journey_id: int,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owner, _, _ = _access(db, current_user, owner_user_id, "view")
    journey = journey_service.get_journey(db, owner.id, journey_id)
    return JourneyOut(**journey_service.serialize_journey(db, journey))


@router.get("/{journey_id}/steps/{step_id}/candidates", response_model=list[CandidateOut])
def step_candidates(
    journey_id: int,
    step_id: int,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owner, _, _ = _access(db, current_user, owner_user_id, "view")
    journey = journey_service.get_journey(db, owner.id, journey_id)
    step = journey_service.get_step(journey, step_id)
    return [
        CandidateOut(**{k: v for k, v in c.items() if k not in ("member", "order")})
        for c in journey_service.suggest_candidates(db, journey, step)
    ]


@router.post("/{journey_id}/steps/{step_id}/actions", response_model=JourneyOut)
def step_action(
    journey_id: int,
    step_id: int,
    payload: StepActionRequest,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owner, role, member = _access(db, current_user, owner_user_id, ACTION_PERMISSION.get(payload.action, "coordinate"))
    journey = journey_service.get_journey(db, owner.id, journey_id)
    step = journey_service.get_step(journey, step_id)
    journey = journey_service.apply_step_action(
        db, journey, step, payload.action, current_user, role, member, payload.note, payload.family_member_id
    )
    return JourneyOut(**journey_service.serialize_journey(db, journey))


@router.post("/{journey_id}/reschedule", response_model=JourneyOut)
def propose_reschedule(
    journey_id: int,
    payload: RescheduleRequest,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Daily Plan Recovery: returns a proposal of dependent changes. Nothing changes until it is applied."""
    owner, role, _ = _access(db, current_user, owner_user_id, "coordinate")
    journey = journey_service.get_journey(db, owner.id, journey_id)
    journey = journey_service.propose_reschedule(db, journey, payload.new_appointment_at, current_user, role, payload.reason)
    return JourneyOut(**journey_service.serialize_journey(db, journey))


@router.post("/{journey_id}/proposals/{proposal_id}/decision", response_model=JourneyOut)
def decide_proposal(
    journey_id: int,
    proposal_id: int,
    payload: ProposalDecision,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owner, role, _ = _access(db, current_user, owner_user_id, "approve")
    journey = journey_service.get_journey(db, owner.id, journey_id)
    proposal = (
        db.query(JourneyChangeProposal)
        .filter(JourneyChangeProposal.id == proposal_id, JourneyChangeProposal.journey_id == journey.id)
        .first()
    )
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found.")
    journey = journey_service.decide_proposal(db, journey, proposal, payload.decision, current_user, role)
    return JourneyOut(**journey_service.serialize_journey(db, journey))


@router.post("/{journey_id}/cancel", response_model=JourneyOut)
def cancel_journey(
    journey_id: int,
    reason: Optional[str] = Query(default=None, max_length=300),
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owner, role, _ = _access(db, current_user, owner_user_id, "coordinate")
    journey = journey_service.get_journey(db, owner.id, journey_id)
    journey = journey_service.cancel_journey(db, journey, current_user, role, reason)
    return JourneyOut(**journey_service.serialize_journey(db, journey))
