"""Initial migration - create all tables

Revision ID: 001_initial
Revises: 
Create Date: 2024-01-15 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create documents table
    op.create_table(
        'documents',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('original_filename', sa.String(length=500), nullable=False),
        sa.Column('stored_filename', sa.String(length=500), nullable=False),
        sa.Column('storage_path', sa.String(length=1000), nullable=False),
        sa.Column('file_size', sa.BigInteger(), nullable=False),
        sa.Column('file_hash', sa.String(length=64), nullable=False),
        sa.Column('mime_type', sa.String(length=100), nullable=False),
        sa.Column('uploaded_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('storage_path')
    )
    
    # Create indexes for documents
    op.create_index('ix_documents_user_id', 'documents', ['user_id'])
    op.create_index('ix_documents_file_hash', 'documents', ['file_hash'])
    op.create_index('ix_documents_uploaded_at', 'documents', ['uploaded_at'])
    op.create_index('idx_documents_user_hash', 'documents', ['user_id', 'file_hash'])
    
    # Create enum for job status (if not exists)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE jobstatus AS ENUM ('pending', 'processing', 'completed', 'failed', 'replaced');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    
    job_status_enum = postgresql.ENUM('pending', 'processing', 'completed', 'failed', 'replaced', name='jobstatus', create_type=False)
    
    # Create jobs table
    op.create_table(
        'jobs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('document_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('status', job_status_enum, nullable=False, server_default='pending'),
        sa.Column('provider_used', sa.String(length=50), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('error_details', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE')
    )
    
    # Create indexes for jobs
    op.create_index('ix_jobs_user_id', 'jobs', ['user_id'])
    op.create_index('ix_jobs_document_id', 'jobs', ['document_id'])
    op.create_index('ix_jobs_status', 'jobs', ['status'])
    op.create_index('ix_jobs_created_at', 'jobs', ['created_at'])
    op.create_index('idx_jobs_user_status', 'jobs', ['user_id', 'status'])
    op.create_index('idx_jobs_document_status', 'jobs', ['document_id', 'status'])
    
    # Create enum for page status (if not exists)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE pagestatus AS ENUM ('success', 'failed');
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)
    
    page_status_enum = postgresql.ENUM('success', 'failed', name='pagestatus', create_type=False)
    
    # Create job_results table
    op.create_table(
        'job_results',
        sa.Column('job_id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('structured_message', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('processing_time_ms', sa.Integer(), nullable=False),
        sa.Column('pages_processed', sa.Integer(), nullable=False),
        sa.Column('pages_failed', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('job_id'),
        sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='CASCADE')
    )
    
    # Create job_pages table
    op.create_table(
        'job_pages',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('job_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('page_number', sa.Integer(), nullable=False),
        sa.Column('status', page_status_enum, nullable=False),
        sa.Column('confidence_score', sa.Float(), nullable=True),
        sa.Column('error_details', postgresql.JSON(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='CASCADE')
    )
    
    # Create indexes for job_pages
    op.create_index('ix_job_pages_job_id', 'job_pages', ['job_id'])
    op.create_index('idx_job_pages_job_page', 'job_pages', ['job_id', 'page_number'])
    
    # Create job_tombstones table
    op.create_table(
        'job_tombstones',
        sa.Column('job_id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('final_status', sa.String(length=50), nullable=False),
        sa.Column('purge_timestamp', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('job_id')
    )
    
    # Create index for job_tombstones
    op.create_index('idx_tombstones_purge_time', 'job_tombstones', ['purge_timestamp'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('idx_tombstones_purge_time', table_name='job_tombstones')
    op.drop_index('idx_job_pages_job_page', table_name='job_pages')
    op.drop_index('ix_job_pages_job_id', table_name='job_pages')
    op.drop_index('idx_jobs_document_status', table_name='jobs')
    op.drop_index('idx_jobs_user_status', table_name='jobs')
    op.drop_index('ix_jobs_created_at', table_name='jobs')
    op.drop_index('ix_jobs_status', table_name='jobs')
    op.drop_index('ix_jobs_document_id', table_name='jobs')
    op.drop_index('ix_jobs_user_id', table_name='jobs')
    op.drop_index('idx_documents_user_hash', table_name='documents')
    op.drop_index('ix_documents_uploaded_at', table_name='documents')
    op.drop_index('ix_documents_file_hash', table_name='documents')
    op.drop_index('ix_documents_user_id', table_name='documents')
    
    # Drop tables
    op.drop_table('job_tombstones')
    op.drop_table('job_pages')
    op.drop_table('job_results')
    op.drop_table('jobs')
    op.drop_table('documents')
    
    # Drop enums
    op.execute('DROP TYPE IF EXISTS pagestatus')
    op.execute('DROP TYPE IF EXISTS jobstatus')

