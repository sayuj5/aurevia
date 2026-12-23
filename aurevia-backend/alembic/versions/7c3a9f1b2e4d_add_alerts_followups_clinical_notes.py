"""Add alert lifecycle, followup metadata, and clinical notes

Revision ID: 7c3a9f1b2e4d
Revises: 29eebd836de8
Create Date: 2026-12-21 21:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7c3a9f1b2e4d'
down_revision: Union[str, None] = '29eebd836de8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'clinical_notes',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('case_id', sa.String(), nullable=False),
        sa.Column('author_id', sa.String(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['author_id'], ['users.id']),
        sa.ForeignKeyConstraint(['case_id'], ['cases.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_clinical_notes_author_id'), 'clinical_notes', ['author_id'], unique=False)
    op.create_index(op.f('ix_clinical_notes_case_id'), 'clinical_notes', ['case_id'], unique=False)

    with op.batch_alter_table('alerts') as batch_op:
        batch_op.add_column(sa.Column('assessment_id', sa.String(), nullable=True))
        batch_op.add_column(sa.Column('tier', sa.String(), server_default='high', nullable=False))
        batch_op.add_column(sa.Column('status', sa.String(), server_default='new', nullable=False))
        batch_op.add_column(sa.Column('acknowledged_by', sa.String(), nullable=True))
        batch_op.add_column(sa.Column('acknowledged_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('resolved_by', sa.String(), nullable=True))
        batch_op.add_column(sa.Column('resolved_at', sa.DateTime(), nullable=True))
        batch_op.create_index('ix_alerts_assessment_id', ['assessment_id'], unique=True)
        batch_op.create_foreign_key('fk_alerts_assessment_id', 'assessments', ['assessment_id'], ['id'])
        batch_op.create_foreign_key('fk_alerts_acknowledged_by', 'users', ['acknowledged_by'], ['id'])
        batch_op.create_foreign_key('fk_alerts_resolved_by', 'users', ['resolved_by'], ['id'])

    with op.batch_alter_table('follow_ups') as batch_op:
        batch_op.add_column(sa.Column('created_by', sa.String(), nullable=True))
        batch_op.add_column(sa.Column('notes', sa.String(), nullable=True))
        batch_op.add_column(sa.Column('updated_at', sa.DateTime(), nullable=True))
        batch_op.create_index('ix_follow_ups_created_by', ['created_by'], unique=False)
        batch_op.create_foreign_key('fk_follow_ups_created_by', 'users', ['created_by'], ['id'])


def downgrade() -> None:
    with op.batch_alter_table('follow_ups') as batch_op:
        batch_op.drop_constraint('fk_follow_ups_created_by', type_='foreignkey')
        batch_op.drop_index('ix_follow_ups_created_by')
        batch_op.drop_column('updated_at')
        batch_op.drop_column('notes')
        batch_op.drop_column('created_by')

    with op.batch_alter_table('alerts') as batch_op:
        batch_op.drop_constraint('fk_alerts_resolved_by', type_='foreignkey')
        batch_op.drop_constraint('fk_alerts_acknowledged_by', type_='foreignkey')
        batch_op.drop_constraint('fk_alerts_assessment_id', type_='foreignkey')
        batch_op.drop_index('ix_alerts_assessment_id')
        batch_op.drop_column('resolved_at')
        batch_op.drop_column('resolved_by')
        batch_op.drop_column('acknowledged_at')
        batch_op.drop_column('acknowledged_by')
        batch_op.drop_column('status')
        batch_op.drop_column('tier')
        batch_op.drop_column('assessment_id')

    op.drop_index(op.f('ix_clinical_notes_case_id'), table_name='clinical_notes')
    op.drop_index(op.f('ix_clinical_notes_author_id'), table_name='clinical_notes')
    op.drop_table('clinical_notes')
