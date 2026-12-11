"""remove_memory_and_add_meds_sos_events_prefs

Revision ID: c3f9a1b2e4d8
Revises: d2a633c79e9e
Create Date: 2026-12-11 22:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c3f9a1b2e4d8"
down_revision: Union[str, Sequence[str], None] = "d2a633c79e9e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Remove obsolete memory storage while preserving user data, and add new SAATHI AI tables."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. Remove obsolete Memory table & profile column without affecting unrelated tables
    if "user_memories" in existing_tables:
        with op.batch_alter_table("user_memories", schema=None) as batch_op:
            indexes = {idx["name"] for idx in inspector.get_indexes("user_memories")}
            for idx_name in ("ix_user_memories_user_id", "ix_user_memories_id"):
                if idx_name in indexes:
                    batch_op.drop_index(idx_name)
        op.drop_table("user_memories")

    if "user_profiles" in existing_tables:
        profile_cols = {col["name"] for col in inspector.get_columns("user_profiles")}
        if "memory_consent" in profile_cols:
            with op.batch_alter_table("user_profiles", schema=None) as batch_op:
                batch_op.drop_column("memory_consent")

    # 2. Extend existing tables cleanly
    if "trusted_contacts" in existing_tables:
        tc_cols = {col["name"] for col in inspector.get_columns("trusted_contacts")}
        with op.batch_alter_table("trusted_contacts", schema=None) as batch_op:
            if "preferred_channels" not in tc_cols:
                batch_op.add_column(
                    sa.Column("preferred_channels", sa.String(length=30), nullable=False, server_default="email")
                )
            if "email_verified" not in tc_cols:
                batch_op.add_column(
                    sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.text("0"))
                )
            if "phone_verified" not in tc_cols:
                batch_op.add_column(
                    sa.Column("phone_verified", sa.Boolean(), nullable=False, server_default=sa.text("0"))
                )

    if "emergency_events" in existing_tables:
        ev_cols = {col["name"] for col in inspector.get_columns("emergency_events")}
        with op.batch_alter_table("emergency_events", schema=None) as batch_op:
            if "latitude" not in ev_cols:
                batch_op.add_column(sa.Column("latitude", sa.Float(), nullable=True))
            if "longitude" not in ev_cols:
                batch_op.add_column(sa.Column("longitude", sa.Float(), nullable=True))
            if "location_accuracy_meters" not in ev_cols:
                batch_op.add_column(sa.Column("location_accuracy_meters", sa.Float(), nullable=True))
            if "maps_url" not in ev_cols:
                batch_op.add_column(sa.Column("maps_url", sa.String(length=500), nullable=True))
            if "selected_contact_ids_json" not in ev_cols:
                batch_op.add_column(sa.Column("selected_contact_ids_json", sa.Text(), nullable=True))

    if "delivery_statuses" in existing_tables:
        ds_cols = {col["name"] for col in inspector.get_columns("delivery_statuses")}
        with op.batch_alter_table("delivery_statuses", schema=None) as batch_op:
            if "recipient_address" not in ds_cols:
                batch_op.add_column(sa.Column("recipient_address", sa.String(length=255), nullable=True))

    # 3. Create new tables
    if "medications" not in existing_tables:
        op.create_table(
            "medications",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=200), nullable=False),
            sa.Column("tablets_per_dose", sa.Integer(), nullable=False),
            sa.Column("dosage_instructions", sa.Text(), nullable=False),
            sa.Column("scheduled_time", sa.String(length=10), nullable=False),
            sa.Column("frequency", sa.String(length=50), nullable=False),
            sa.Column("start_date", sa.Date(), nullable=False),
            sa.Column("end_date", sa.Date(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        with op.batch_alter_table("medications", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_medications_id"), ["id"], unique=False)
            batch_op.create_index(batch_op.f("ix_medications_user_id"), ["user_id"], unique=False)

    if "medication_reminders" not in existing_tables:
        op.create_table(
            "medication_reminders",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("medication_id", sa.Integer(), nullable=False),
            sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("notified", sa.Boolean(), nullable=False),
            sa.Column("scheduler_job_id", sa.String(length=128), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["medication_id"], ["medications.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        with op.batch_alter_table("medication_reminders", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_medication_reminders_id"), ["id"], unique=False)
            batch_op.create_index(batch_op.f("ix_medication_reminders_medication_id"), ["medication_id"], unique=False)
            batch_op.create_index(batch_op.f("ix_medication_reminders_scheduled_at"), ["scheduled_at"], unique=False)
            batch_op.create_index(batch_op.f("ix_medication_reminders_user_id"), ["user_id"], unique=False)

    if "social_events" not in existing_tables:
        op.create_table(
            "social_events",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("event_date", sa.Date(), nullable=False),
            sa.Column("event_time", sa.String(length=10), nullable=False),
            sa.Column("location_or_link", sa.String(length=500), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("attendance_status", sa.String(length=30), nullable=False),
            sa.Column("reminder_at_event_time", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        with op.batch_alter_table("social_events", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_social_events_event_date"), ["event_date"], unique=False)
            batch_op.create_index(batch_op.f("ix_social_events_id"), ["id"], unique=False)
            batch_op.create_index(batch_op.f("ix_social_events_user_id"), ["user_id"], unique=False)

    if "event_reminders" not in existing_tables:
        op.create_table(
            "event_reminders",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("social_event_id", sa.Integer(), nullable=False),
            sa.Column("reminder_type", sa.String(length=30), nullable=False),
            sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("sent", sa.Boolean(), nullable=False),
            sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("scheduler_job_id", sa.String(length=128), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["social_event_id"], ["social_events.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        with op.batch_alter_table("event_reminders", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_event_reminders_id"), ["id"], unique=False)
            batch_op.create_index(batch_op.f("ix_event_reminders_scheduled_at"), ["scheduled_at"], unique=False)
            batch_op.create_index(batch_op.f("ix_event_reminders_social_event_id"), ["social_event_id"], unique=False)
            batch_op.create_index(batch_op.f("ix_event_reminders_user_id"), ["user_id"], unique=False)

    if "notification_preferences" not in existing_tables:
        op.create_table(
            "notification_preferences",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("sound_enabled", sa.Boolean(), nullable=False),
            sa.Column("sound_volume", sa.Float(), nullable=False),
            sa.Column("email_enabled", sa.Boolean(), nullable=False),
            sa.Column("whatsapp_enabled", sa.Boolean(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("user_id"),
        )
        with op.batch_alter_table("notification_preferences", schema=None) as batch_op:
            batch_op.create_index(batch_op.f("ix_notification_preferences_id"), ["id"], unique=False)


def downgrade() -> None:
    """Restore previous schema state cleanly."""
    op.drop_table("notification_preferences")
    op.drop_table("event_reminders")
    op.drop_table("social_events")
    op.drop_table("medication_reminders")
    op.drop_table("medications")

    with op.batch_alter_table("delivery_statuses", schema=None) as batch_op:
        batch_op.drop_column("recipient_address")

    with op.batch_alter_table("emergency_events", schema=None) as batch_op:
        batch_op.drop_column("selected_contact_ids_json")
        batch_op.drop_column("maps_url")
        batch_op.drop_column("location_accuracy_meters")
        batch_op.drop_column("longitude")
        batch_op.drop_column("latitude")

    with op.batch_alter_table("trusted_contacts", schema=None) as batch_op:
        batch_op.drop_column("phone_verified")
        batch_op.drop_column("email_verified")
        batch_op.drop_column("preferred_channels")

    with op.batch_alter_table("user_profiles", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("memory_consent", sa.Boolean(), nullable=False, server_default=sa.text("0"))
        )

    op.create_table(
        "user_memories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("key", sa.String(length=120), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("user_approved", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
