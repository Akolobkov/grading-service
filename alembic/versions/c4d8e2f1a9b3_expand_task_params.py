"""expand task params: rows, cols, nptypes, perc

Revision ID: c4d8e2f1a9b3
Revises: b7f3c9d1e2a4
Create Date: 2026-12-01 12:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c4d8e2f1a9b3'
down_revision: Union[str, None] = 'b7f3c9d1e2a4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('submissions', sa.Column('task_rows', sa.Integer(), nullable=True))
    op.add_column('submissions', sa.Column('task_cols', sa.Integer(), nullable=True))
    op.add_column('submissions', sa.Column('task_nptypes', sa.Integer(), nullable=True))
    op.add_column('submissions', sa.Column('task_perc', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('submissions', 'task_perc')
    op.drop_column('submissions', 'task_nptypes')
    op.drop_column('submissions', 'task_cols')
    op.drop_column('submissions', 'task_rows')