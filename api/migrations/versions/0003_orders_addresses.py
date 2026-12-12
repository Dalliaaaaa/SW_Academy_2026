"""주문 내역: 배송 상태·배송지, 기본 배송지, 간편로그인에서 받은 값(이메일·성별·생년월일)

- orders.status: placed/paid/shipped → paid(결제완료)/shipping(배송중)/delivered(배송완료)/cancelled
  예전 값은 placed·paid → paid, shipped → shipping 으로 옮긴다.
- orders: 받는 분·연락처·주소·요청 사항, 배송 시작·완료·취소 시각
- addresses: 회원의 기본 배송지 (첫 주문 때 저장)
- signup_tickets: email, sex, birth_date (가입 화면 미리 채우기)

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE orders SET status = 'shipping' WHERE status = 'shipped'")
    op.execute("UPDATE orders SET status = 'paid' WHERE status = 'placed'")
    with op.batch_alter_table('orders') as b:
        b.drop_constraint('ck_order_status', type_='check')
        b.create_check_constraint('ck_order_status', "status IN ('paid','shipping','delivered','cancelled')")
        for name, length in (('recipient', 50), ('phone', 20), ('zipcode', 10), ('address1', 200),
                             ('address2', 100), ('memo', 100)):
            b.add_column(sa.Column(name, sa.String(length=length), nullable=True))
        for name in ('shipped_at', 'delivered_at', 'cancelled_at'):
            b.add_column(sa.Column(name, sa.DateTime(timezone=True), nullable=True))
    op.create_table('addresses',
    sa.Column('user_id', sa.String(length=32), nullable=False),
    sa.Column('recipient', sa.String(length=50), nullable=False),
    sa.Column('phone', sa.String(length=20), nullable=False),
    sa.Column('zipcode', sa.String(length=10), nullable=True),
    sa.Column('address1', sa.String(length=200), nullable=False),
    sa.Column('address2', sa.String(length=100), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id')
    )
    with op.batch_alter_table('signup_tickets') as b:
        b.add_column(sa.Column('email', sa.String(length=255), nullable=True))
        b.add_column(sa.Column('sex', sa.String(length=10), nullable=True))
        b.add_column(sa.Column('birth_date', sa.Date(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('signup_tickets') as b:
        b.drop_column('birth_date')
        b.drop_column('sex')
        b.drop_column('email')
    op.drop_table('addresses')
    op.execute("UPDATE orders SET status = 'shipped' WHERE status IN ('shipping', 'delivered')")
    with op.batch_alter_table('orders') as b:
        for name in ('cancelled_at', 'delivered_at', 'shipped_at', 'memo', 'address2', 'address1', 'zipcode',
                     'phone', 'recipient'):
            b.drop_column(name)
        b.drop_constraint('ck_order_status', type_='check')
        b.create_check_constraint('ck_order_status', "status IN ('placed','paid','shipped','cancelled')")
