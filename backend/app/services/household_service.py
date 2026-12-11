"""Household tasks and shopping list service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.household import HouseholdTask, ShoppingListItem
from backend.app.schemas.household import (
    HouseholdTaskCreate,
    HouseholdTaskUpdate,
    ShoppingItemCreate,
    ShoppingItemUpdate,
)


def list_household_tasks(
    db: Session,
    user_id: int,
    category: Optional[str] = None,
) -> list[HouseholdTask]:
    query = db.query(HouseholdTask).filter(HouseholdTask.user_id == user_id)
    if category and category != "all":
        query = query.filter(HouseholdTask.category == category)
    return query.order_by(
        HouseholdTask.is_completed.asc(),
        HouseholdTask.due_date.asc(),
        HouseholdTask.id.desc(),
    ).all()


def get_household_task(db: Session, user_id: int, task_id: int) -> Optional[HouseholdTask]:
    return (
        db.query(HouseholdTask)
        .filter(HouseholdTask.id == task_id, HouseholdTask.user_id == user_id)
        .first()
    )


def create_household_task(db: Session, user_id: int, data: HouseholdTaskCreate) -> HouseholdTask:
    task = HouseholdTask(
        user_id=user_id,
        title=data.title.strip(),
        category=data.category,
        due_date=data.due_date,
        is_recurring=data.is_recurring,
        recurrence_pattern=data.recurrence_pattern if data.is_recurring else None,
        notes=data.notes.strip() if data.notes else None,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def update_household_task(db: Session, task: HouseholdTask, data: HouseholdTaskUpdate) -> HouseholdTask:
    updates = data.model_dump(exclude_unset=True)
    if "is_completed" in updates:
        completed = bool(updates["is_completed"])
        task.completed_at = datetime.now(timezone.utc) if completed else None
    for key, value in updates.items():
        setattr(task, key, value)
    if not task.is_recurring:
        task.recurrence_pattern = None
    db.commit()
    db.refresh(task)
    return task


def delete_household_task(db: Session, task: HouseholdTask) -> None:
    db.delete(task)
    db.commit()


def list_shopping_items(db: Session, user_id: int) -> list[ShoppingListItem]:
    return (
        db.query(ShoppingListItem)
        .filter(ShoppingListItem.user_id == user_id)
        .order_by(ShoppingListItem.is_purchased.asc(), ShoppingListItem.id.desc())
        .all()
    )


def get_shopping_item(db: Session, user_id: int, item_id: int) -> Optional[ShoppingListItem]:
    return (
        db.query(ShoppingListItem)
        .filter(ShoppingListItem.id == item_id, ShoppingListItem.user_id == user_id)
        .first()
    )


def create_shopping_item(db: Session, user_id: int, data: ShoppingItemCreate) -> ShoppingListItem:
    item = ShoppingListItem(
        user_id=user_id,
        name=data.name.strip(),
        quantity=(data.quantity or "1").strip(),
        category=(data.category or "groceries").strip(),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_shopping_item(db: Session, item: ShoppingListItem, data: ShoppingItemUpdate) -> ShoppingListItem:
    updates = data.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


def delete_shopping_item(db: Session, item: ShoppingListItem) -> None:
    db.delete(item)
    db.commit()
