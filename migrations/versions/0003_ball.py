"""Store per-chat participants and recent ball answers."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.create_table(
        "participants",
        sa.Column("chat_id", sa.BigInteger(), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), primary_key=True),
        sa.Column("first_name", sa.String(), nullable=False),
    )
    op.create_table(
        "ball_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("fingerprint", sa.String(), nullable=False),
    )
    op.create_index("ix_ball_recent", "ball_history", ["chat_id", "category", "id"])


def downgrade():
    op.drop_table("ball_history")
    op.drop_table("participants")
