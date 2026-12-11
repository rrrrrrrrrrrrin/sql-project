"""link publishers to accounts

Revision ID: 121a398c845d
Revises: b128a629be18
Create Date: 2026-12-12 02:00:01.860210

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '121a398c845d'
down_revision: Union[str, Sequence[str], None] = 'b128a629be18'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    # Add account_id to publishers
    op.add_column(
        'publishers',
        sa.Column('account_id', sa.Integer(), nullable=True)
    )

    # Add unique constraint
    op.create_unique_constraint(
        'uq_publishers_account_id',
        'publishers',
        ['account_id']
    )

    # Add foreign key
    op.create_foreign_key(
        'fk_publishers_account_id_accounts',
        'publishers',
        'accounts',
        ['account_id'],
        ['account_id'],
        ondelete='CASCADE'
    )


def downgrade() -> None:
    """Downgrade schema."""

    # Remove foreign key
    op.drop_constraint(
        'fk_publishers_account_id_accounts',
        'publishers',
        type_='foreignkey'
    )

    # Remove unique constraint
    op.drop_constraint(
        'uq_publishers_account_id',
        'publishers',
        type_='unique'
    )

    # Remove account_id column
    op.drop_column('publishers', 'account_id')
