"""결제 (KG이니시스 테스트 결제): payments 표, 주문 상태에 결제 대기·환불 추가.

- orders.status: pending(결제 대기) / paid / shipping / delivered / cancelled / refunded(환불됨)
- payments: 주문 하나에 결제 시도 여러 번. 승인되면 refund_due_at 에 자동 환불 (테스트용, payments.py)

Revision ID: 0006
Revises: 0005
"""
from alembic import op
import sqlalchemy as sa


revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('orders') as b:
        b.drop_constraint('ck_order_status', type_='check')
        b.create_check_constraint(
            'ck_order_status', "status IN ('pending','paid','shipping','delivered','cancelled','refunded')")
    op.create_table(
        'payments',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('order_id', sa.String(length=32), nullable=False),
        sa.Column('user_id', sa.String(length=32), nullable=False),
        sa.Column('provider', sa.String(length=20), nullable=False),
        sa.Column('mid', sa.String(length=20), nullable=False),
        sa.Column('oid', sa.String(length=40), nullable=False),
        sa.Column('amount', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('tid', sa.String(length=64), nullable=True),
        sa.Column('pay_method', sa.String(length=20), nullable=True),
        sa.Column('card_name', sa.String(length=40), nullable=True),
        sa.Column('card_num', sa.String(length=40), nullable=True),
        sa.Column('appl_num', sa.String(length=20), nullable=True),
        sa.Column('error', sa.String(length=300), nullable=True),
        sa.Column('raw', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('refund_due_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('refunded_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('ready','approved','failed','refunded','refund_failed')", name='ck_payment_status'),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('oid', name='uq_payments_oid'),
    )
    with op.batch_alter_table('payments') as b:
        b.create_index('ix_payments_order_id', ['order_id'], unique=False)
        b.create_index('ix_payments_refund_due', ['status', 'refund_due_at'], unique=False)


def downgrade() -> None:
    op.drop_table('payments')
    op.execute("DELETE FROM orders WHERE status = 'pending'")
    op.execute("UPDATE orders SET status = 'cancelled' WHERE status = 'refunded'")
    with op.batch_alter_table('orders') as b:
        b.drop_constraint('ck_order_status', type_='check')
        b.create_check_constraint('ck_order_status', "status IN ('paid','shipping','delivered','cancelled')")
