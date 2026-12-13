"""Track group availability, trigger settings and bug reports."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    op.add_column("chats", sa.Column("title", sa.String()))
    op.add_column(
        "chats", sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.add_column(
        "chats", sa.Column("triggers", sa.Boolean(), nullable=False, server_default=sa.true())
    )
    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("author_id", sa.BigInteger(), nullable=False),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.current_timestamp()
        ),
    )


def downgrade():
    op.drop_table("reports")
    with op.batch_alter_table("chats") as batch:
        for name in ("triggers", "active", "title"):
            batch.drop_column(name)
