"""add task params to submissions

Revision ID: e2e4aff6e9a9
Revises: 605ce9ace5b3
Create Date: 2026-10-19 15:59:30.322479
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e2e4aff6e9a9'
down_revision: Union[str, None] = '605ce9ace5b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('submissions', sa.Column('task_ntypes', sa.Integer(), nullable=True))
    op.add_column('submissions', sa.Column('task_size', sa.Integer(), nullable=True))
    op.add_column('submissions', sa.Column('task_weather', sa.Boolean(), nullable=True))
    op.add_column('submissions', sa.Column('task_temp', sa.String(length=8), nullable=True))
    op.add_column('submissions', sa.Column('task_difficulty', sa.Float(), nullable=True))
    op.create_index(
        'ix_submissions_task_difficulty',
        'submissions',
        ['task_difficulty'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index('ix_submissions_task_difficulty', table_name='submissions')
    op.drop_column('submissions', 'task_difficulty')
    op.drop_column('submissions', 'task_temp')
    op.drop_column('submissions', 'task_weather')
    op.drop_column('submissions', 'task_size')
    op.drop_column('submissions', 'task_ntypes')