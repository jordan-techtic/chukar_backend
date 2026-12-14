"""Make name/code uniqueness apply to active (non soft-deleted) rows only.

Revision ID: 20261214_0014
Revises: 898fbafc71b8
Create Date: 2026-12-14

Services soft-delete rows (``is_active = false``) and check uniqueness only among
active rows, but the database enforced uniqueness over *all* rows. Deleting a
category/holiday/activity type/activity/filter preset and re-creating one with the
same name therefore raised an IntegrityError (HTTP 500). This revision replaces the
full unique indexes/constraints with partial unique indexes ``WHERE is_active``
(matching the ORM models' ``__table_args__``), and aligns model/migration drift:

* ``activities.campaign_code`` keeps a plain ``ix_activities_campaign_code`` lookup
  index plus ``uq_activities_campaign_code_active``.
* ``activities.scheduled_date`` gets ``ix_activities_scheduled_date`` (declared
  ``index=True`` on the model but never created by a migration).

Downgrade restores the full unique indexes. It fails if inactive rows now duplicate
an active row's name; deduplicate (or hard-delete inactive rows) before downgrading.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261214_0014"
down_revision: str | None = "898fbafc71b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ACTIVE = "is_active"
_ACTIVE_CODE = "is_active AND campaign_code IS NOT NULL"


def _partial_kwargs(where: str) -> dict[str, object]:
    return {"postgresql_where": sa.text(where), "sqlite_where": sa.text(where)}


# (old full-unique index name, table, columns) -> replaced by non-unique lookup index
_SINGLE_NAME_INDEXES = (
    ("ix_categories_category_name", "categories", "category_name"),
    ("ix_holidays_holiday_name", "holidays", "holiday_name"),
    ("ix_activity_types_activity_name", "activity_types", "activity_name"),
)

# (new partial unique index name, table, columns, where)
_PARTIAL_UNIQUE = (
    ("uq_categories_category_name_active", "categories", ["category_name"], _ACTIVE),
    ("uq_holidays_holiday_name_active", "holidays", ["holiday_name"], _ACTIVE),
    (
        "uq_activity_types_activity_name_active",
        "activity_types",
        ["activity_name"],
        _ACTIVE,
    ),
    (
        "uq_activities_name_end_date_active",
        "activities",
        ["activity_name", "end_date"],
        _ACTIVE,
    ),
    (
        "uq_activities_event_title_end_date_active",
        "activities",
        ["event_title", "end_date"],
        _ACTIVE,
    ),
    ("uq_activities_campaign_code_active", "activities", ["campaign_code"], _ACTIVE_CODE),
    (
        "uq_marketing_calendar_filters_user_fingerprint_active",
        "marketing_calendar_filters",
        ["user_id", "fingerprint"],
        _ACTIVE,
    ),
)


# Names a model-driven ``create_all``/autogenerate (the "alex auto" revisions) may
# have produced instead of the numbered migrations' names. Dropped IF EXISTS on
# PostgreSQL so the upgrade works on either lineage.
_LEGACY_UNIQUE_CONSTRAINTS = (
    ("categories", "categories_category_name_key"),
    ("holidays", "holidays_holiday_name_key"),
    ("activity_types", "activity_types_activity_name_key"),
    ("activities", "activities_campaign_code_key"),
    ("marketing_calendar_filters", "uq_marketing_calendar_filters_user_fingerprint"),
)


def _is_postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _drop_index_if_exists(name: str, table: str) -> None:
    if _is_postgres():
        op.execute(sa.text(f'DROP INDEX IF EXISTS "{name}"'))
    else:
        op.drop_index(name, table_name=table)


def upgrade() -> None:
    """Swap full unique indexes/constraints for partial ones scoped to active rows."""
    for index_name, table, column in _SINGLE_NAME_INDEXES:
        _drop_index_if_exists(index_name, table)
        op.create_index(index_name, table, [column], unique=False)

    _drop_index_if_exists("uq_activities_name_end_date", "activities")
    _drop_index_if_exists("uq_activities_event_title_end_date", "activities")
    _drop_index_if_exists("ix_activities_campaign_code", "activities")
    if _is_postgres():  # may exist if the schema came from create_all/autogenerate
        _drop_index_if_exists("ix_activities_scheduled_date", "activities")
    op.create_index("ix_activities_campaign_code", "activities", ["campaign_code"], unique=False)
    op.create_index(
        "ix_activities_scheduled_date", "activities", ["scheduled_date"], unique=False
    )

    if _is_postgres():
        for table, constraint in _LEGACY_UNIQUE_CONSTRAINTS:
            op.execute(
                sa.text(f'ALTER TABLE "{table}" DROP CONSTRAINT IF EXISTS "{constraint}"')
            )
    else:
        with op.batch_alter_table("marketing_calendar_filters") as batch_op:
            batch_op.drop_constraint(
                "uq_marketing_calendar_filters_user_fingerprint", type_="unique"
            )

    for index_name, table, columns, where in _PARTIAL_UNIQUE:
        op.create_index(index_name, table, columns, unique=True, **_partial_kwargs(where))


def downgrade() -> None:
    """Restore full (all-rows) unique indexes/constraints."""
    for index_name, table, _columns, _where in reversed(_PARTIAL_UNIQUE):
        op.drop_index(index_name, table_name=table)

    with op.batch_alter_table("marketing_calendar_filters") as batch_op:
        batch_op.create_unique_constraint(
            "uq_marketing_calendar_filters_user_fingerprint",
            ["user_id", "fingerprint"],
        )

    op.drop_index("ix_activities_scheduled_date", table_name="activities")
    op.drop_index("ix_activities_campaign_code", table_name="activities")
    op.create_index("ix_activities_campaign_code", "activities", ["campaign_code"], unique=True)
    op.create_index(
        "uq_activities_event_title_end_date",
        "activities",
        ["event_title", "end_date"],
        unique=True,
    )
    op.create_index(
        "uq_activities_name_end_date",
        "activities",
        ["activity_name", "end_date"],
        unique=True,
    )

    for index_name, table, column in reversed(_SINGLE_NAME_INDEXES):
        op.drop_index(index_name, table_name=table)
        op.create_index(index_name, table, [column], unique=True)
