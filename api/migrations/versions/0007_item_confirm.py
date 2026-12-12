"""주문 상품마다 구매 확정: order_items.confirmed_at

상품 하나씩 '받았어요'를 누를 수 있게 한다. 주문의 모든 상품이 확정되면 주문이 배송완료가 된다.
예전에 배송완료된 주문의 상품은 그 주문의 delivered_at 을 확정 시각으로 채운다.

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import sqlalchemy as sa


revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('order_items') as b:
        b.add_column(sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE order_items SET confirmed_at = (SELECT delivered_at FROM orders WHERE orders.id = order_items.order_id) "
               "WHERE order_id IN (SELECT id FROM orders WHERE status = 'delivered')")


def downgrade() -> None:
    with op.batch_alter_table('order_items') as b:
        b.drop_column('confirmed_at')
