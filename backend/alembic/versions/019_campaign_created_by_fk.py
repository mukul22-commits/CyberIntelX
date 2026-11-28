"""Restore the campaigns.created_by foreign key.

Revision ID: 019_campaign_created_by_fk
Revises: 018_campaigns
"""

import sqlalchemy as sa
from alembic import op


revision: str = "019_campaign_created_by_fk"
down_revision: str = "018_campaigns"
branch_labels = None
depends_on = None

CONSTRAINT_NAME = "campaigns_created_by_fkey"


def upgrade() -> None:
    bind = op.get_bind()

    schema = bind.execute(
        sa.text("SELECT current_schema()")
    ).scalar_one_or_none()

    if not schema:
        raise RuntimeError("Unable to determine the current database schema.")

    inspector = sa.inspect(bind)
    tables = inspector.get_table_names(schema=schema)

    if "campaigns" not in tables or "users" not in tables:
        raise RuntimeError(
            "Required campaigns/users tables are missing."
        )

    campaign_columns = {
        column["name"]
        for column in inspector.get_columns("campaigns", schema=schema)
    }
    user_columns = {
        column["name"]
        for column in inspector.get_columns("users", schema=schema)
    }

    if "created_by" not in campaign_columns or "id" not in user_columns:
        raise RuntimeError(
            "Required campaigns.created_by or users.id column is missing."
        )

    # Confirm both columns are PostgreSQL UUIDs.
    type_check = bind.execute(
        sa.text(
            """
            SELECT
                c.relname AS table_name,
                a.attname AS column_name,
                a.atttypid = 'uuid'::regtype AS is_uuid
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            JOIN pg_attribute a ON a.attrelid = c.oid
            WHERE n.nspname = :schema
              AND (
                    (c.relname = 'campaigns' AND a.attname = 'created_by')
                 OR (c.relname = 'users' AND a.attname = 'id')
              )
              AND a.attnum > 0
              AND NOT a.attisdropped
            """
        ),
        {"schema": schema},
    ).mappings().all()

    type_results = {
        (row["table_name"], row["column_name"]): row["is_uuid"]
        for row in type_check
    }

    if (
        type_results.get(("campaigns", "created_by")) is not True
        or type_results.get(("users", "id")) is not True
    ):
        raise RuntimeError(
            "Both campaigns.created_by and users.id must be PostgreSQL UUID columns."
        )

    # Require a single-column PRIMARY KEY or UNIQUE constraint.
    # This avoids incorrectly accepting partial unique indexes.
    id_is_unique = bind.execute(
        sa.text(
            """
            SELECT EXISTS (
                SELECT 1
                FROM pg_constraint con
                JOIN pg_class tbl
                    ON tbl.oid = con.conrelid
                JOIN pg_namespace ns
                    ON ns.oid = tbl.relnamespace
                JOIN pg_attribute att
                    ON att.attrelid = tbl.oid
                   AND att.attname = 'id'
                   AND att.attnum > 0
                   AND NOT att.attisdropped
                WHERE ns.nspname = :schema
                  AND tbl.relname = 'users'
                  AND con.contype IN ('p', 'u')
                  AND con.conkey = ARRAY[att.attnum]::smallint[]
            )
            """
        ),
        {"schema": schema},
    ).scalar_one()

    if not id_is_unique:
        raise RuntimeError(
            "users.id must have a single-column PRIMARY KEY "
            "or UNIQUE constraint."
        )

    # Detect an existing relationship before creating anything.
    foreign_keys = inspector.get_foreign_keys(
        "campaigns", schema=schema
    )

    for foreign_key in foreign_keys:
        if foreign_key.get("constrained_columns") == ["created_by"]:
            is_expected = (
                foreign_key.get("referred_table") == "users"
                and (foreign_key.get("referred_schema") or schema) == schema
                and foreign_key.get("referred_columns") == ["id"]
            )

            if is_expected:
                return

            raise RuntimeError(
                "campaigns.created_by already has a different "
                "foreign-key relationship. Manual review required."
            )

    # Refuse to reuse a constraint name already occupied on campaigns.
    preparer = bind.dialect.identifier_preparer
    quoted_schema = preparer.quote_schema(schema)
    campaigns_table = (
        f"{quoted_schema}.{preparer.quote('campaigns')}"
    )
    users_table = f"{quoted_schema}.{preparer.quote('users')}"

    existing_name = bind.execute(
        sa.text(
            """
            SELECT contype
            FROM pg_constraint
            WHERE conrelid = to_regclass(:table_name)
              AND conname = :constraint_name
            """
        ),
        {
            "table_name": f"{schema}.campaigns",
            "constraint_name": CONSTRAINT_NAME,
        },
    ).scalar_one_or_none()

    if existing_name is not None:
        raise RuntimeError(
            f"Constraint name {CONSTRAINT_NAME!r} is already in use "
            "on campaigns. Manual review required."
        )

    # Never create a foreign key while orphaned creator references exist.
    orphan_count = bind.execute(
        sa.text(
            f"""
            SELECT COUNT(*)
            FROM {campaigns_table} AS c
            LEFT JOIN {users_table} AS u
                ON u.id = c.created_by
            WHERE c.created_by IS NOT NULL
              AND u.id IS NULL
            """
        )
    ).scalar_one()

    if orphan_count:
        raise RuntimeError(
            f"Cannot add foreign key: {orphan_count} orphaned "
            "campaign creator references found."
        )

    op.create_foreign_key(
        CONSTRAINT_NAME,
        "campaigns",
        "users",
        ["created_by"],
        ["id"],
        source_schema=schema,
        referent_schema=schema,
    )


def downgrade() -> None:
    bind = op.get_bind()

    schema = bind.execute(
        sa.text("SELECT current_schema()")
    ).scalar_one_or_none()

    if not schema:
        raise RuntimeError("Unable to determine the current database schema.")

    inspector = sa.inspect(bind)
    foreign_keys = inspector.get_foreign_keys(
        "campaigns", schema=schema
    )

    if any(
        foreign_key.get("name") == CONSTRAINT_NAME
        for foreign_key in foreign_keys
    ):
        op.drop_constraint(
            CONSTRAINT_NAME,
            "campaigns",
            type_="foreignkey",
            schema=schema,
        )

