"""Add recommendation models

Revision ID: 002
Revises: 001
Create Date: 2026-02-06 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create feedback_records table
    op.create_table('feedback_records',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('task_id', sa.String(length=36), nullable=False),
        sa.Column('epoch', sa.Integer(), nullable=False),
        sa.Column('sample_index', sa.Integer(), nullable=False),
        sa.Column('feedback_type', sa.String(length=20), nullable=False),
        sa.Column('session_id', sa.String(length=36), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.ForeignKeyConstraint(['task_id'], ['training_tasks.task_id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_feedback_records_epoch'), 'feedback_records', ['epoch'], unique=False)
    op.create_index(op.f('ix_feedback_records_session_id'), 'feedback_records', ['session_id'], unique=False)
    op.create_index(op.f('ix_feedback_records_task_id'), 'feedback_records', ['task_id'], unique=False)
    
    # Create recommendation_sessions table
    op.create_table('recommendation_sessions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('session_id', sa.String(length=36), nullable=False),
        sa.Column('task_id', sa.String(length=36), nullable=False),
        sa.Column('epoch', sa.Integer(), nullable=False),
        sa.Column('strategy', sa.String(length=50), nullable=False),
        sa.Column('budget', sa.Integer(), nullable=False),
        sa.Column('suggested_indices', sa.JSON(), nullable=False),
        sa.Column('scores', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=True),
        sa.ForeignKeyConstraint(['task_id'], ['training_tasks.task_id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_recommendation_sessions_session_id'), 'recommendation_sessions', ['session_id'], unique=True)
    op.create_index(op.f('ix_recommendation_sessions_task_id'), 'recommendation_sessions', ['task_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_recommendation_sessions_task_id'), table_name='recommendation_sessions')
    op.drop_index(op.f('ix_recommendation_sessions_session_id'), table_name='recommendation_sessions')
    op.drop_table('recommendation_sessions')
    op.drop_index(op.f('ix_feedback_records_task_id'), table_name='feedback_records')
    op.drop_index(op.f('ix_feedback_records_session_id'), table_name='feedback_records')
    op.drop_index(op.f('ix_feedback_records_epoch'), table_name='feedback_records')
    op.drop_table('feedback_records')
