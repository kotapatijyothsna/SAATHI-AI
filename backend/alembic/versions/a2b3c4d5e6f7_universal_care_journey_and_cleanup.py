"""universal_care_journey_and_cleanup

Revision ID: a2b3c4d5e6f7
Revises: f1a2b3c4d5e6
Create Date: 2026-12-12 04:00:00.000000

"""
from datetime import datetime, timezone
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a2b3c4d5e6f7"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


DEFAULT_CATEGORIES = [
    {
        "slug": "medical_care",
        "name": "Medical Care",
        "description": "Hospital visits, doctor consultations, medical test schedules, treatment follow-ups, and recovery progress.",
        "icon": "Stethoscope",
        "color": "primary",
        "recommended_agents": json.dumps(["health_reminder", "routine"]),
        "sample_prompts": json.dumps([
            "I want to recover after my hospital treatment with follow-up appointments and daily check-ins.",
            "Track my cardiology consultations, blood test schedules, and recovery milestones.",
        ]),
        "sort_order": 1,
    },
    {
        "slug": "medication_care",
        "name": "Medication Care",
        "description": "User-entered medicine schedules, reminders, missed dose tracking, adherence history, and optional trusted contact escalation.",
        "icon": "Pill",
        "color": "teal",
        "recommended_agents": json.dumps(["health_reminder", "safety"]),
        "sample_prompts": json.dumps([
            "Help me follow my morning and evening prescribed medicine schedule and track adherence.",
            "Set up user-entered medication reminders with trusted contact alerts if missed.",
        ]),
        "sort_order": 2,
    },
    {
        "slug": "mental_wellness",
        "name": "Mental Wellness",
        "description": "Daily emotional check-ins, stress management activities, mood tracking, personal wellness goals, and positive habits.",
        "icon": "Brain",
        "color": "primary",
        "recommended_agents": json.dumps(["wellbeing"]),
        "sample_prompts": json.dumps([
            "I want to improve my mental wellness and reduce daily stress.",
            "Create a calming evening routine with breathing exercises, mood check-ins, and journaling.",
        ]),
        "sort_order": 3,
    },
    {
        "slug": "daily_living",
        "name": "Daily Living Care",
        "description": "Daily routines, water reminders, meal schedules, sleep schedules, light exercise reminders, and everyday responsibilities.",
        "icon": "Sun",
        "color": "teal",
        "recommended_agents": json.dumps(["routine", "household"]),
        "sample_prompts": json.dumps([
            "Build a balanced daily living plan with hydration, regular meals, light walks, and sleep timing.",
            "Keep my morning routine, water intake, and household responsibilities on track.",
        ]),
        "sort_order": 4,
    },
    {
        "slug": "elderly_care",
        "name": "Elderly Care",
        "description": "Daily check-ins, routine monitoring, medication schedules, appointment tracking, caregiver updates, and family support.",
        "icon": "HeartHandshake",
        "color": "primary",
        "recommended_agents": json.dumps(["health_reminder", "routine", "safety", "social_connection"]),
        "sample_prompts": json.dumps([
            "My father needs assistance managing his daily routine, medicines and hospital appointments.",
            "Coordinate daily elderly check-ins, hydration reminders, and weekly family updates.",
        ]),
        "sort_order": 5,
    },
    {
        "slug": "personal_care",
        "name": "Personal Care",
        "description": "Fitness goals, healthy lifestyle plans, personal development goals, habit tracking, and wellness activities.",
        "icon": "Sparkles",
        "color": "teal",
        "recommended_agents": json.dumps(["routine", "wellbeing"]),
        "sample_prompts": json.dumps([
            "Create a 30-day healthy lifestyle plan with morning stretching, reading, and hydration habits.",
            "Help me track daily walking, balanced nutrition, and personal growth goals.",
        ]),
        "sort_order": 6,
    },
    {
        "slug": "caregiver_support",
        "name": "Caregiver Support",
        "description": "Caregiver assignments, care schedules, family coordination, care progress updates, and important task tracking.",
        "icon": "Users",
        "color": "primary",
        "recommended_agents": json.dumps(["social_connection", "routine"]),
        "sample_prompts": json.dumps([
            "Coordinate weekly caregiver shifts, grocery pickups, and care progress updates for our family.",
            "Organize family support tasks, doctor visit prep, and respite self-care reminders.",
        ]),
        "sort_order": 7,
    },
]


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. Remove WhatsApp option safely while preserving all saved trusted contacts
    if "trusted_contacts" in existing_tables:
        bind.execute(
            sa.text("UPDATE trusted_contacts SET preferred_channels = 'email' WHERE preferred_channels != 'email'")
        )

    if "notification_preferences" in existing_tables:
        np_cols = {c["name"] for c in inspector.get_columns("notification_preferences")}
        if "whatsapp_enabled" in np_cols:
            with op.batch_alter_table("notification_preferences") as batch_op:
                batch_op.drop_column("whatsapp_enabled")

    # 2. Care Journey Categories table
    if "care_journey_categories" not in existing_tables:
        op.create_table(
            "care_journey_categories",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("slug", sa.String(length=60), nullable=False, unique=True),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("icon", sa.String(length=60), nullable=False, server_default="HeartPulse"),
            sa.Column("color", sa.String(length=40), nullable=False, server_default="primary"),
            sa.Column("recommended_agents", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("sample_prompts", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_care_journey_categories_id", "care_journey_categories", ["id"])
        op.create_index("ix_care_journey_categories_slug", "care_journey_categories", ["slug"], unique=True)

        now = datetime.now(timezone.utc)
        for cat in DEFAULT_CATEGORIES:
            bind.execute(
                sa.text(
                    "INSERT INTO care_journey_categories "
                    "(slug, name, description, icon, color, recommended_agents, sample_prompts, is_active, sort_order, created_at) "
                    "VALUES (:slug, :name, :description, :icon, :color, :recommended_agents, :sample_prompts, :is_active, :sort_order, :created_at)"
                ),
                {**cat, "is_active": True, "created_at": now},
            )

    # 3. Extend care_journeys safely
    if "care_journeys" in existing_tables:
        cj_cols = {c["name"] for c in inspector.get_columns("care_journeys")}
        with op.batch_alter_table("care_journeys") as batch_op:
            if "category_id" not in cj_cols:
                batch_op.add_column(sa.Column("category_id", sa.Integer(), nullable=True))
            if "category" not in cj_cols:
                batch_op.add_column(
                    sa.Column("category", sa.String(length=60), nullable=False, server_default="medical_care")
                )
            if "description" not in cj_cols:
                batch_op.add_column(sa.Column("description", sa.Text(), nullable=True))
            if "start_date" not in cj_cols:
                batch_op.add_column(sa.Column("start_date", sa.Date(), nullable=True))
            if "end_date" not in cj_cols:
                batch_op.add_column(sa.Column("end_date", sa.Date(), nullable=True))
            if "ai_plan_json" not in cj_cols:
                batch_op.add_column(sa.Column("ai_plan_json", sa.Text(), nullable=True))
            if "ai_summary" not in cj_cols:
                batch_op.add_column(sa.Column("ai_summary", sa.Text(), nullable=True))
            if "progress_percentage" not in cj_cols:
                batch_op.add_column(
                    sa.Column("progress_percentage", sa.Float(), nullable=False, server_default="0.0")
                )
            if "reminder_preferences_json" not in cj_cols:
                batch_op.add_column(sa.Column("reminder_preferences_json", sa.Text(), nullable=True))
            if "agents_used_json" not in cj_cols:
                batch_op.add_column(sa.Column("agents_used_json", sa.Text(), nullable=True))

    # 4. Create care_journey_tasks
    if "care_journey_tasks" not in existing_tables:
        op.create_table(
            "care_journey_tasks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("journey_id", sa.Integer(), sa.ForeignKey("care_journeys.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("task_category", sa.String(length=50), nullable=False, server_default="general"),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="pending"),
            sa.Column("is_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("priority", sa.String(length=20), nullable=False, server_default="medium"),
            sa.Column("frequency", sa.String(length=30), nullable=False, server_default="once"),
            sa.Column("reminder_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("reminder_time", sa.String(length=10), nullable=True),
            sa.Column("reminder_settings_json", sa.Text(), nullable=True),
            sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_care_journey_tasks_id", "care_journey_tasks", ["id"])
        op.create_index("ix_care_journey_tasks_journey_id", "care_journey_tasks", ["journey_id"])
        op.create_index("ix_care_journey_tasks_user_id", "care_journey_tasks", ["user_id"])

    # 5. Create care_journey_progress
    if "care_journey_progress" not in existing_tables:
        op.create_table(
            "care_journey_progress",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("journey_id", sa.Integer(), sa.ForeignKey("care_journeys.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("total_tasks", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("completed_tasks", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("pending_tasks", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("missed_tasks", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("progress_percentage", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("milestone_note", sa.Text(), nullable=True),
            sa.Column("ai_recommendation", sa.Text(), nullable=True),
            sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_care_journey_progress_id", "care_journey_progress", ["id"])
        op.create_index("ix_care_journey_progress_journey_id", "care_journey_progress", ["journey_id"])
        op.create_index("ix_care_journey_progress_user_id", "care_journey_progress", ["user_id"])

    # 6. Create care_journey_checkins
    if "care_journey_checkins" not in existing_tables:
        op.create_table(
            "care_journey_checkins",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("journey_id", sa.Integer(), sa.ForeignKey("care_journeys.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("mood_score", sa.Integer(), nullable=True),
            sa.Column("energy_level", sa.Integer(), nullable=True),
            sa.Column("status_label", sa.String(length=40), nullable=False, server_default="okay"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("feedback", sa.Text(), nullable=True),
            sa.Column("ai_response", sa.Text(), nullable=True),
            sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_care_journey_checkins_id", "care_journey_checkins", ["id"])
        op.create_index("ix_care_journey_checkins_journey_id", "care_journey_checkins", ["journey_id"])
        op.create_index("ix_care_journey_checkins_user_id", "care_journey_checkins", ["user_id"])

    # 7. Create care_journey_reminders
    if "care_journey_reminders" not in existing_tables:
        op.create_table(
            "care_journey_reminders",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("journey_id", sa.Integer(), sa.ForeignKey("care_journeys.id", ondelete="CASCADE"), nullable=False),
            sa.Column(
                "task_id", sa.Integer(), sa.ForeignKey("care_journey_tasks.id", ondelete="CASCADE"), nullable=True
            ),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("reminder_id", sa.Integer(), sa.ForeignKey("reminders.id", ondelete="SET NULL"), nullable=True),
            sa.Column(
                "medication_id", sa.Integer(), sa.ForeignKey("medications.id", ondelete="SET NULL"), nullable=True
            ),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("remind_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("reminder_type", sa.String(length=40), nullable=False, server_default="general"),
            sa.Column("is_recurring", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("recurrence_pattern", sa.String(length=30), nullable=True),
            sa.Column("escalate_on_miss", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="scheduled"),
            sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_care_journey_reminders_id", "care_journey_reminders", ["id"])
        op.create_index("ix_care_journey_reminders_journey_id", "care_journey_reminders", ["journey_id"])
        op.create_index("ix_care_journey_reminders_user_id", "care_journey_reminders", ["user_id"])


def downgrade() -> None:
    op.drop_table("care_journey_reminders")
    op.drop_table("care_journey_checkins")
    op.drop_table("care_journey_progress")
    op.drop_table("care_journey_tasks")
    with op.batch_alter_table("care_journeys") as batch_op:
        for col in (
            "agents_used_json",
            "reminder_preferences_json",
            "progress_percentage",
            "ai_summary",
            "ai_plan_json",
            "end_date",
            "start_date",
            "description",
            "category",
            "category_id",
        ):
            batch_op.drop_column(col)
    op.drop_table("care_journey_categories")
    with op.batch_alter_table("notification_preferences") as batch_op:
        batch_op.add_column(sa.Column("whatsapp_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
