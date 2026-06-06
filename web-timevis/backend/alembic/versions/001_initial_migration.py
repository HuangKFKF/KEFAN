"""Initial migration

Revision ID: 001
Revises: 
Create Date: 2024-02-04 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create datasets table
    op.create_table('datasets',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('original_filename', sa.String(length=255), nullable=False),
        sa.Column('file_path', sa.String(length=500), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=False),
        sa.Column('file_format', sa.String(length=50), nullable=False),
        sa.Column('num_samples', sa.Integer(), nullable=True),
        sa.Column('num_features', sa.Integer(), nullable=True),
        sa.Column('num_classes', sa.Integer(), nullable=True),
        sa.Column('class_names', sa.JSON(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=True),
        sa.Column('upload_time', sa.DateTime(), nullable=True),
        sa.Column('validation_time', sa.DateTime(), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create training_tasks table
    op.create_table('training_tasks',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('dataset_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('task_name', sa.String(length=255), nullable=False),
        sa.Column('training_mode', sa.String(length=50), nullable=False),
        sa.Column('config', sa.JSON(), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=True),
        sa.Column('progress', sa.Float(), nullable=True),
        sa.Column('current_epoch', sa.Integer(), nullable=True),
        sa.Column('total_epochs', sa.Integer(), nullable=True),
        sa.Column('created_time', sa.DateTime(), nullable=True),
        sa.Column('start_time', sa.DateTime(), nullable=True),
        sa.Column('end_time', sa.DateTime(), nullable=True),
        sa.Column('results', sa.JSON(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('log_file_path', sa.String(length=500), nullable=True),
        sa.Column('model_path', sa.String(length=500), nullable=True),
        sa.Column('checkpoint_path', sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(['dataset_id'], ['datasets.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create visualizations table
    op.create_table('visualizations',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('task_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('visualization_type', sa.String(length=50), nullable=True),
        sa.Column('embedding_data_path', sa.String(length=500), nullable=True),
        sa.Column('background_image_path', sa.String(length=500), nullable=True),
        sa.Column('animation_data_path', sa.String(length=500), nullable=True),
        sa.Column('metadata_path', sa.String(length=500), nullable=True),
        sa.Column('dimensions', sa.Integer(), nullable=True),
        sa.Column('num_points', sa.Integer(), nullable=True),
        sa.Column('num_epochs', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=True),
        sa.Column('created_time', sa.DateTime(), nullable=True),
        sa.Column('updated_time', sa.DateTime(), nullable=True),
        sa.Column('config', sa.JSON(), nullable=True),
        sa.Column('statistics', sa.JSON(), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['task_id'], ['training_tasks.id'], ),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('visualizations')
    op.drop_table('training_tasks')
    op.drop_table('datasets')