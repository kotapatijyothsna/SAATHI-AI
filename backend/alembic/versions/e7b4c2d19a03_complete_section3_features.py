"""complete_section3_features

Revision ID: e7b4c2d19a03
Revises: c3f9a1b2e4d8
Create Date: 2026-12-12 00:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e7b4c2d19a03"
down_revision: Union[str, Sequence[str], None] = "c3f9a1b2e4d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add Section 3 tables and profile/contact/emergency columns cleanly."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "user_profiles" in existing_tables:
        cols = {c["name"] for c in inspector.get_columns("user_profiles")}
        with op.batch_alter_table("user_profiles", schema=None) as batch_op:
            if "home_address" not in cols:
                batch_op.add_column(sa.Column("home_address", sa.Text(), nullable=True))
            if "preferred_hospital" not in cols:
                batch_op.add_column(sa.Column("preferred_hospital", sa.String(length=200), nullable=True))
            if "emergency_medical_notes" not in cols:
                batch_op.add_column(sa.Column("emergency_medical_notes", sa.Text(), nullable=True))
            if "share_address_in_emergency" not in cols:
                batch_op.add_column(
                    sa.Column("share_address_in_emergency", sa.Boolean(), nullable=False, server_default=sa.text("1"))
                )
            if "share_medical_notes_in_emergency" not in cols:
                batch_op.add_column(
                    sa.Column("share_medical_notes_in_emergency", sa.Boolean(), nullable=False, server_default=sa.text("0"))
                )
            if "monitoring_enabled" not in cols:
                batch_op.add_column(
                    sa.Column("monitoring_enabled", sa.Boolean(), nullable=False, server_default=sa.text("1"))
                )
            if "location_sharing_enabled" not in cols:
                batch_op.add_column(
                    sa.Column("location_sharing_enabled", sa.Boolean(), nullable=False, server_default=sa.text("1"))
                )
            if "safety_paused" not in cols:
                batch_op.add_column(
                    sa.Column("safety_paused", sa.Boolean(), nullable=False, server_default=sa.text("0"))
                )
            if "safety_paused_until" not in cols:
                batch_op.add_column(sa.Column("safety_paused_until", sa.DateTime(timezone=True), nullable=True))
            if "safety_pause_reason" not in cols:
                batch_op.add_column(sa.Column("safety_pause_reason", sa.String(length=255), nullable=True))
            if "share_daily_summary" not in cols:
                batch_op.add_column(
                    sa.Column("share_daily_summary", sa.Boolean(), nullable=False, server_default=sa.text("0"))
                )

    if "trusted_contacts" in existing_tables:
        tc_cols = {c["name"] for c in inspector.get_columns("trusted_contacts")}
        with op.batch_alter_table("trusted_contacts", schema=None) as batch_op:
            if "escalation_order" not in tc_cols:
                batch_op.add_column(
                    sa.Column("escalation_order", sa.Integer(), nullable=False, server_default=sa.text("1"))
                )
            if "availability_preferences" not in tc_cols:
                batch_op.add_column(sa.Column("availability_preferences", sa.String(length=255), nullable=True))
            if "is_available" not in tc_cols:
                batch_op.add_column(
                    sa.Column("is_available", sa.Boolean(), nullable=False, server_default=sa.text("1"))
                )

    if "emergency_events" in existing_tables:
        ev_cols = {c["name"] for c in inspector.get_columns("emergency_events")}
        with op.batch_alter_table("emergency_events", schema=None) as batch_op:
            if "is_false_alarm" not in ev_cols:
                batch_op.add_column(
                    sa.Column("is_false_alarm", sa.Boolean(), nullable=False, server_default=sa.text("0"))
                )
            if "false_alarm_reason" not in ev_cols:
                batch_op.add_column(sa.Column("false_alarm_reason", sa.Text(), nullable=True))
            if "reported_by_name" not in ev_cols:
                batch_op.add_column(sa.Column("reported_by_name", sa.String(length=150), nullable=True))

    if "family_members" not in existing_tables:
        op.create_table(
            "family_members",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("owner_user_id", sa.Integer(), nullable=False),
            sa.Column("member_user_id", sa.Integer(), nullable=True),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("phone", sa.String(length=40), nullable=True),
            sa.Column("relationship_label", sa.String(length=80), nullable=True),
            sa.Column("role", sa.String(length=30), nullable=False),
            sa.Column("invite_code", sa.String(length=64), nullable=False),
            sa.Column("invite_status", sa.String(length=20), nullable=False),
            sa.Column("escalation_order", sa.Integer(), nullable=False),
            sa.Column("availability_preferences", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["member_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        with op.batch_alter_table("family_members", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_family_members_id"), ["id"], unique=False)
            batch_op.create_index(batch_op.f("ix_family_members_invite_code"), ["invite_code"], unique=True)
            batch_op.create_index(batch_op.f("ix_family_members_member_user_id"), ["member_user_id"], unique=False)
            batch_op.create_index(batch_op.f("ix_family_members_owner_user_id"), ["owner_user_id"], unique=False)

    if "permissions" not in existing_tables:
        op.create_table(
            "permissions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("family_member_id", sa.Integer(), nullable=False),
            sa.Column("data_scope", sa.String(length=40), nullable=False),
            sa.Column("action_scope", sa.String(length=40), nullable=False),
            sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["family_member_id"], ["family_members.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        with op.batch_alter_table("permissions", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_permissions_family_member_id"), ["family_member_id"], unique=False)
            batch_op.create_index(batch_op.f("ix_permissions_id"), ["id"], unique=False)
            batch_op.create_index(batch_op.f("ix_permissions_user_id"), ["user_id"], unique=False)

    if "care_tasks" not in existing_tables:
        op.create_table(
            "care_tasks",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("task_type", sa.String(length=40), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("follow_up_date", sa.Date(), nullable=True),
            sa.Column("follow_up_notes", sa.Text(), nullable=True),
            sa.Column("location_name", sa.String(length=200), nullable=True),
            sa.Column("location_address", sa.Text(), nullable=True),
            sa.Column("checklist_json", sa.Text(), nullable=True),
            sa.Column("transport_provider", sa.String(length=150), nullable=True),
            sa.Column("estimated_cost", sa.String(length=100), nullable=True),
            sa.Column("cancellation_policy", sa.String(length=255), nullable=True),
            sa.Column("booking_status", sa.String(length=30), nullable=False),
            sa.Column("requires_approval", sa.Boolean(), nullable=False),
            sa.Column("approval_state", sa.String(length=30), nullable=False),
            sa.Column("assigned_member_id", sa.Integer(), nullable=True),
            sa.Column("assigned_status", sa.String(length=30), nullable=False),
            sa.Column("failure_reason", sa.Text(), nullable=True),
            sa.Column("inaccuracy_note", sa.Text(), nullable=True),
            sa.Column("created_by_user_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["assigned_member_id"], ["family_members.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        with op.batch_alter_table("care_tasks", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_care_tasks_assigned_member_id"), ["assigned_member_id"], unique=False)
            batch_op.create_index(batch_op.f("ix_care_tasks_due_at"), ["due_at"], unique=False)
            batch_op.create_index(batch_op.f("ix_care_tasks_id"), ["id"], unique=False)
            batch_op.create_index(batch_op.f("ix_care_tasks_user_id"), ["user_id"], unique=False)

    if "family_messages" not in existing_tables:
        op.create_table(
            "family_messages",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("owner_user_id", sa.Integer(), nullable=False),
            sa.Column("sender_user_id", sa.Integer(), nullable=True),
            sa.Column("sender_name", sa.String(length=150), nullable=False),
            sa.Column("sender_role", sa.String(length=30), nullable=False),
            sa.Column("recipient_member_id", sa.Integer(), nullable=True),
            sa.Column("message_type", sa.String(length=40), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("shared_with_family", sa.Boolean(), nullable=False),
            sa.Column("related_object_type", sa.String(length=50), nullable=True),
            sa.Column("related_object_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["recipient_member_id"], ["family_members.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["sender_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        with op.batch_alter_table("family_messages", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_family_messages_id"), ["id"], unique=False)
            batch_op.create_index(batch_op.f("ix_family_messages_owner_user_id"), ["owner_user_id"], unique=False)

    if "audit_logs" not in existing_tables:
        op.create_table(
            "audit_logs",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("owner_user_id", sa.Integer(), nullable=False),
            sa.Column("actor_user_id", sa.Integer(), nullable=True),
            sa.Column("actor_name", sa.String(length=150), nullable=False),
            sa.Column("actor_role", sa.String(length=40), nullable=False),
            sa.Column("action", sa.String(length=80), nullable=False),
            sa.Column("object_type", sa.String(length=60), nullable=False),
            sa.Column("object_id", sa.Integer(), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("details_json", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        with op.batch_alter_table("audit_logs", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_audit_logs_id"), ["id"], unique=False)
            batch_op.create_index(batch_op.f("ix_audit_logs_owner_user_id"), ["owner_user_id"], unique=False)


def downgrade() -> None:
    """Drop Section 3 tables and columns."""
    op.drop_table("audit_logs")
    op.drop_table("family_messages")
    op.drop_table("care_tasks")
    op.drop_table("permissions")
    op.drop_table("family_members")

    with op.batch_alter_table("emergency_events", schema=None) as batch_op:
        batch_op.drop_column("reported_by_name")
        batch_op.drop_column("false_alarm_reason")
        batch_op.drop_column("is_false_alarm")

    with op.batch_alter_table("trusted_contacts", schema=None) as batch_op:
        batch_op.drop_column("is_available")
        batch_op.drop_column("availability_preferences")
        batch_op.drop_column("escalation_order")

    with op.batch_alter_table("user_profiles", schema=None) as batch_op:
        batch_op.drop_column("share_daily_summary")
        batch_op.drop_column("safety_pause_reason")
        batch_op.drop_column("safety_paused_until")
        batch_op.drop_column("safety_paused")
        batch_op.drop_column("location_sharing_enabled")
        batch_op.drop_column("monitoring_enabled")
        batch_op.drop_column("share_medical_notes_in_emergency")
        batch_op.drop_column("share_address_in_emergency")
        batch_op.drop_column("emergency_medical_notes")
        batch_op.drop_column("preferred_hospital")
        batch_op.drop_column("home_address")
