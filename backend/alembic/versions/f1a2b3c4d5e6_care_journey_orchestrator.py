"""care_journey_orchestrator

Revision ID: f1a2b3c4d5e6
Revises: e7b4c2d19a03
Create Date: 2026-12-12 02:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "e7b4c2d19a03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Care journeys, dependent steps (verification ladder) and recovery proposals."""
    existing = set(sa.inspect(op.get_bind()).get_table_names())

    if "care_journeys" not in existing:
        op.create_table(
            "care_journeys",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("journey_type", sa.String(length=40), nullable=False, server_default="appointment"),
            sa.Column("request_text", sa.Text(), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="needs_details"),
            sa.Column("appointment_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("location_name", sa.String(length=200), nullable=True),
            sa.Column("purpose", sa.String(length=200), nullable=True),
            sa.Column("needs_transport", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("needs_companion", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("extraction_source", sa.String(length=20), nullable=False, server_default="rules"),
            sa.Column("reminder_id", sa.Integer(), sa.ForeignKey("reminders.id", ondelete="SET NULL"), nullable=True),
            sa.Column("idempotency_key", sa.String(length=80), nullable=True),
            sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_care_journeys_id", "care_journeys", ["id"])
        op.create_index("ix_care_journeys_user_id", "care_journeys", ["user_id"])
        op.create_index("ix_care_journeys_idempotency_key", "care_journeys", ["idempotency_key"])

    if "journey_steps" not in existing:
        op.create_table(
            "journey_steps",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("journey_id", sa.Integer(), sa.ForeignKey("care_journeys.id", ondelete="CASCADE"), nullable=False),
            sa.Column("step_key", sa.String(length=40), nullable=False),
            sa.Column("step_type", sa.String(length=40), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("detail", sa.Text(), nullable=True),
            sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("depends_on", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="proposed"),
            sa.Column("requires_approval", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("uses_provider", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "owner_member_id", sa.Integer(), sa.ForeignKey("family_members.id", ondelete="SET NULL"), nullable=True
            ),
            sa.Column("owner_status", sa.String(length=20), nullable=False, server_default="unassigned"),
            sa.Column("offer_expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("declined_member_ids", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("provider_name", sa.String(length=150), nullable=True),
            sa.Column("provider_reference", sa.String(length=80), nullable=True),
            sa.Column("estimated_cost", sa.String(length=100), nullable=True),
            sa.Column("cancellation_policy", sa.String(length=255), nullable=True),
            sa.Column("verified_by", sa.String(length=150), nullable=True),
            sa.Column("verification_note", sa.Text(), nullable=True),
            sa.Column("failure_reason", sa.Text(), nullable=True),
            sa.Column("needs_reconfirmation", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_journey_steps_id", "journey_steps", ["id"])
        op.create_index("ix_journey_steps_journey_id", "journey_steps", ["journey_id"])

    if "journey_change_proposals" not in existing:
        op.create_table(
            "journey_change_proposals",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "journey_id", sa.Integer(), sa.ForeignKey("care_journeys.id", ondelete="CASCADE"), nullable=False
            ),
            sa.Column("change_type", sa.String(length=30), nullable=False, server_default="reschedule"),
            sa.Column("old_value", sa.String(length=80), nullable=True),
            sa.Column("new_value", sa.String(length=80), nullable=True),
            sa.Column("impacts_json", sa.Text(), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("proposed_by", sa.String(length=150), nullable=True),
            sa.Column("decided_by", sa.String(length=150), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_journey_change_proposals_id", "journey_change_proposals", ["id"])
        op.create_index("ix_journey_change_proposals_journey_id", "journey_change_proposals", ["journey_id"])


def downgrade() -> None:
    op.drop_table("journey_change_proposals")
    op.drop_table("journey_steps")
    op.drop_table("care_journeys")
