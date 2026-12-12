"""가입을 끝낸 사람만 회원: 약관 동의 시각·연락 이메일, 소셜 첫 로그인 대기표

- users.terms_agreed_at: 필수 약관에 동의하고 가입 정보를 낸 시각. 이 값이 없으면 로그인되지 않는다.
- users.email: 연락·알림용 이메일 (소셜 가입자도 받는다. 로그인 수단과는 별개)
- signup_tickets: 소셜 로그인은 됐지만 아직 가입 화면을 안 낸 사람 (회원 아님, 30분 뒤 무효)

기존 회원 중 성별이나 생년월일을 낸 사람은 가입을 끝낸 것으로 본다.
그렇지 않은 회원(간편로그인만 하고 정보를 안 낸 계정)은 다음 로그인 때 가입 화면을 다시 거친다.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('users') as b:
        b.add_column(sa.Column('email', sa.String(length=255), nullable=True))
        b.add_column(sa.Column('terms_agreed_at', sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE users SET terms_agreed_at = created_at WHERE sex IS NOT NULL OR birth_date IS NOT NULL")
    op.create_table('signup_tickets',
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('provider', sa.String(length=20), nullable=False),
    sa.Column('provider_user_id', sa.String(length=255), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=True),
    sa.Column('next_path', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('token_hash')
    )


def downgrade() -> None:
    op.drop_table('signup_tickets')
    with op.batch_alter_table('users') as b:
        b.drop_column('terms_agreed_at')
        b.drop_column('email')
