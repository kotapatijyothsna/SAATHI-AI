"""Routine tasks CRUD and completion service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.routine import RoutineTask
from backend.app.schemas.routine import RoutineCreate, RoutineUpdate
from backend.app.services import CheckInScheduler


def list_routine_tasks(
    db: Session,
    user_id: int,
    routine_type: Optional[str] = None,
) -> list[RoutineTask]:
    query = db.query(RoutineTask).filter(RoutineTask.user_id == user_id)
    if routine_type and routine_type != "all":
        query = query.filter(RoutineTask.routine_type == routine_type)
    return query.order_by(
        RoutineTask.is_completed.asc(),
        RoutineTask.sort_order.asc(),
        RoutineTask.scheduled_time.asc(),
        RoutineTask.id.asc(),
    ).all()


def get_routine_task(db: Session, user_id: int, task_id: int) -> Optional[RoutineTask]:
    return (
        db.query(RoutineTask)
        .filter(RoutineTask.id == task_id, RoutineTask.user_id == user_id)
        .first()
    )


def create_routine_task(db: Session, user_id: int, data: RoutineCreate) -> RoutineTask:
    task = RoutineTask(
        user_id=user_id,
        title=data.title.strip(),
        description=data.description.strip() if data.description else None,
        routine_type=data.routine_type,
        scheduled_time=data.scheduled_time,
        is_recurring=data.is_recurring,
        sort_order=data.sort_order,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    tz_name = task.user.profile.timezone if task.user and task.user.profile else "Asia/Kolkata"
    CheckInScheduler.schedule_routine_task(task, tz_name=tz_name)
    return task


def update_routine_task(db: Session, task: RoutineTask, data: RoutineUpdate) -> RoutineTask:
    updates = data.model_dump(exclude_unset=True)
    if "is_completed" in updates:
        completed = bool(updates["is_completed"])
        task.completed_at = datetime.now(timezone.utc) if completed else None
    for key, value in updates.items():
        setattr(task, key, value)
    db.commit()
    db.refresh(task)
    CheckInScheduler.cancel_routine_task_job(task.id)
    tz_name = task.user.profile.timezone if task.user and task.user.profile else "Asia/Kolkata"
    CheckInScheduler.schedule_routine_task(task, tz_name=tz_name)
    return task


def toggle_complete_routine(db: Session, task: RoutineTask, completed: Optional[bool] = None) -> RoutineTask:
    new_state = (not task.is_completed) if completed is None else completed
    task.is_completed = new_state
    task.completed_at = datetime.now(timezone.utc) if new_state else None
    db.commit()
    db.refresh(task)
    return task


def delete_routine_task(db: Session, task: RoutineTask) -> None:
    task_id = task.id
    db.delete(task)
    db.commit()
    CheckInScheduler.cancel_routine_task_job(task_id)
