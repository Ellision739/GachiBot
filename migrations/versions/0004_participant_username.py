"""Track public Telegram usernames for group participants."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    op.add_column("participants", sa.Column("username", sa.String(), nullable=True))


def downgrade():
    op.drop_column("participants", "username")
