"""initial database migration

Revision ID: 001_initial
Revises: 
Create Date: 2026-08-24 07:45:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001_initial'
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    # Create PostgreSQL Enum Types
    op.execute("CREATE TYPE impairment_level AS ENUM ('normal', 'mild_impairment', 'moderate_impairment', 'severe_impairment')")
    op.execute("CREATE TYPE flag_type AS ENUM ('pairwise_interaction', 'anticholinergic_burden', 'sedative_load', 'duplicate_therapy', 'clearance_clustering')")

    # Create Patients Table
    op.create_table(
        'patients',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('age', sa.Integer(), nullable=False),
        sa.Column('sex', sa.String(), nullable=False),
        sa.Column(
            'renal_function', 
            postgresql.ENUM('normal', 'mild_impairment', 'moderate_impairment', 'severe_impairment', name='impairment_level', create_type=False), 
            nullable=False
        ),
        sa.Column(
            'hepatic_function', 
            postgresql.ENUM('normal', 'mild_impairment', 'moderate_impairment', 'severe_impairment', name='impairment_level', create_type=False), 
            nullable=False
        ),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)
    )

    # Create Medications Table
    op.create_table(
        'medications',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('patients.id', ondelete='CASCADE'), nullable=False),
        sa.Column('drug_name_raw', sa.String(), nullable=False),
        sa.Column('rxnorm_cui', sa.String(), nullable=True),
        sa.Column('dose', sa.String(), nullable=False),
        sa.Column('frequency', sa.String(), nullable=False),
        sa.Column('added_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)
    )

    # Create Drug Reference Table
    op.create_table(
        'drug_references',
        sa.Column('rxnorm_cui', sa.String(), primary_key=True),
        sa.Column('generic_name', sa.String(), nullable=False),
        sa.Column('drug_class', sa.String(), nullable=False),
        sa.Column('anticholinergic_score', sa.Integer(), nullable=False),
        sa.Column('is_sedative', sa.Boolean(), nullable=False),
        sa.Column('is_renally_cleared', sa.Boolean(), nullable=False),
        sa.Column('is_hepatically_cleared', sa.Boolean(), nullable=False)
    )

    # Create Interaction Flags Table
    op.create_table(
        'interaction_flags',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('patients.id', ondelete='CASCADE'), nullable=False),
        sa.Column(
            'flag_type', 
            postgresql.ENUM('pairwise_interaction', 'anticholinergic_burden', 'sedative_load', 'duplicate_therapy', 'clearance_clustering', name='flag_type', create_type=False), 
            nullable=False
        ),
        sa.Column('severity', sa.Integer(), nullable=False),
        sa.Column('involved_medication_ids', sa.JSON(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('evidence', sa.JSON(), nullable=False)
    )

    # Create Reviews Table
    op.create_table(
        'reviews',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('patient_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('patients.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('overall_risk_score', sa.Integer(), nullable=True),
        sa.Column('report_json', sa.JSON(), nullable=True)
    )

def downgrade() -> None:
    op.drop_table('reviews')
    op.drop_table('interaction_flags')
    op.drop_table('drug_references')
    op.drop_table('medications')
    op.drop_table('patients')
    
    # Drop Custom PostgreSQL Enum Types
    op.execute("DROP TYPE flag_type")
    op.execute("DROP TYPE impairment_level")
