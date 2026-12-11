"""Household tasks and shopping list endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.user import User
from backend.app.schemas.household import (
    HouseholdTaskCreate,
    HouseholdTaskOut,
    HouseholdTaskUpdate,
    ShoppingItemCreate,
    ShoppingItemOut,
    ShoppingItemUpdate,
)
from backend.app.services import household_service

router = APIRouter(prefix="/api/household", tags=["Household"])


@router.get("/tasks", response_model=list[HouseholdTaskOut])
def get_household_tasks(
    category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = household_service.list_household_tasks(db, current_user.id, category=category)
    return [HouseholdTaskOut.model_validate(r) for r in rows]


@router.post("/tasks", response_model=HouseholdTaskOut, status_code=status.HTTP_201_CREATED)
def create_household_task(
    payload: HouseholdTaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = household_service.create_household_task(db, current_user.id, payload)
    return HouseholdTaskOut.model_validate(row)


@router.put("/tasks/{task_id}", response_model=HouseholdTaskOut)
def update_household_task(
    task_id: int,
    payload: HouseholdTaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = household_service.get_household_task(db, current_user.id, task_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Household task not found.")
    updated = household_service.update_household_task(db, row, payload)
    return HouseholdTaskOut.model_validate(updated)


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_household_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = household_service.get_household_task(db, current_user.id, task_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Household task not found.")
    household_service.delete_household_task(db, row)


@router.get("/shopping", response_model=list[ShoppingItemOut])
def get_shopping_items(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = household_service.list_shopping_items(db, current_user.id)
    return [ShoppingItemOut.model_validate(r) for r in rows]


@router.post("/shopping", response_model=ShoppingItemOut, status_code=status.HTTP_201_CREATED)
def create_shopping_item(
    payload: ShoppingItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = household_service.create_shopping_item(db, current_user.id, payload)
    return ShoppingItemOut.model_validate(row)


@router.put("/shopping/{item_id}", response_model=ShoppingItemOut)
def update_shopping_item(
    item_id: int,
    payload: ShoppingItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = household_service.get_shopping_item(db, current_user.id, item_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shopping item not found.")
    updated = household_service.update_shopping_item(db, row, payload)
    return ShoppingItemOut.model_validate(updated)


@router.delete("/shopping/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_shopping_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = household_service.get_shopping_item(db, current_user.id, item_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shopping item not found.")
    household_service.delete_shopping_item(db, row)
