"""닉네임: 후기 등에 이름 대신 보이는 이름. 회원마다 다르게 (대소문자 무시).

- users.nickname (2~12자, 같은 닉네임 불가). 예전 회원은 비어 있고, 회원 정보 수정에서 정한다.
- signup_tickets.nickname: 카카오·네이버 별명을 가입 화면에 미리 채우기

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('users') as b:
        b.add_column(sa.Column('nickname', sa.String(length=20), nullable=True))
        b.add_column(sa.Column('nickname_key', sa.String(length=20), nullable=True))
        b.create_unique_constraint('uq_users_nickname_key', ['nickname_key'])
    with op.batch_alter_table('signup_tickets') as b:
        b.add_column(sa.Column('nickname', sa.String(length=20), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('signup_tickets') as b:
        b.drop_column('nickname')
    with op.batch_alter_table('users') as b:
        b.drop_constraint('uq_users_nickname_key', type_='unique')
        b.drop_column('nickname_key')
        b.drop_column('nickname')
