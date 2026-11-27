"""add functional and lint scoring

Revision ID: b7f3c9d1e2a4
Revises: e2e4aff6e9a9
Create Date: 2026-11-27 12:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'b7f3c9d1e2a4'
down_revision: Union[str, None] = 'e2e4aff6e9a9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- functional scoring ---
    op.add_column('submissions', sa.Column('measurements', postgresql.JSONB(), nullable=True))
    op.add_column('submissions', sa.Column('functional_metrics', postgresql.JSONB(), nullable=True))
    op.add_column('submissions', sa.Column('functional_score', sa.Float(), nullable=True))
    op.add_column('submissions', sa.Column('functional_error', sa.String(length=32), nullable=True))
    op.add_column('submissions', sa.Column('functional_version', sa.String(length=32), nullable=True))
    op.add_column('submissions', sa.Column('functional_max_time_ms', sa.Float(), nullable=True))
    op.add_column('submissions', sa.Column('functional_max_memory_kb', sa.Float(), nullable=True))

    # --- lint scoring ---
    op.add_column('submissions', sa.Column('lint_feedback', postgresql.JSONB(), nullable=True))
    op.add_column('submissions', sa.Column('lint_score', sa.Float(), nullable=True))
    op.add_column('submissions', sa.Column('lint_version', sa.String(length=32), nullable=True))

    # --- partial indexes ---
    op.create_index(
        'ix_submissions_task_size_graded',
        'submissions',
        ['task_external_id', 'task_size'],
        unique=False,
        postgresql_where=sa.text("status = 'graded' AND functional_metrics IS NOT NULL"),
    )
    op.create_index(
        'ix_submissions_functional_threshold',
        'submissions',
        ['task_external_id', 'task_size', 'functional_max_time_ms'],
        unique=False,
        postgresql_where=sa.text("status = 'graded' AND functional_max_time_ms IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index('ix_submissions_functional_threshold', table_name='submissions')
    op.drop_index('ix_submissions_task_size_graded', table_name='submissions')

    op.drop_column('submissions', 'lint_version')
    op.drop_column('submissions', 'lint_score')
    op.drop_column('submissions', 'lint_feedback')

    op.drop_column('submissions', 'functional_max_memory_kb')
    op.drop_column('submissions', 'functional_max_time_ms')
    op.drop_column('submissions', 'functional_version')
    op.drop_column('submissions', 'functional_error')
    op.drop_column('submissions', 'functional_score')
    op.drop_column('submissions', 'functional_metrics')
    op.drop_column('submissions', 'measurements')