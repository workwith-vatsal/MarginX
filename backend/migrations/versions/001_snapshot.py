"""Initial MarginX snapshot schema."""
from alembic import op

from app.db.schema_v1 import metadata

revision = "001"
down_revision = None


def upgrade():
    metadata.create_all(op.get_bind(), checkfirst=False)


def downgrade():
    metadata.drop_all(op.get_bind(), checkfirst=False)
