"""Read-only financial facts at line and order grain."""
from pathlib import Path

from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    sql = Path(__file__).with_name("002_facts.sql").read_text(encoding="utf8")
    op.get_bind().exec_driver_sql(sql)


def downgrade():
    op.execute("DROP VIEW order_facts")
    op.execute("DROP VIEW line_facts")
