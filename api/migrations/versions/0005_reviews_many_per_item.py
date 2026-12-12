"""리뷰: 같은 회원이 같은 상품에 리뷰를 여러 개 가질 수 있게 (데이터셋 사용자는 같은 상품을 여러 번 리뷰했다).

- reviews 의 UNIQUE(user_id, item_id) 를 없애고, 같은 칸에 보통 색인을 둔다.
- 웹에서 새로 쓰는 리뷰는 여전히 상품마다 하나 (main.py add_review 가 막는다). 데이터셋에서 가져온 리뷰만 여러 개.

Revision ID: 0005
Revises: 0004
"""
from alembic import op
import sqlalchemy as sa


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def _reviews(unique: bool) -> sa.Table:
    """SQLite 는 이름 없는 UNIQUE 를 뺄 수 없어서 표를 이 정의로 다시 만든다 (batch copy_from)."""
    return sa.Table(
        'reviews', sa.MetaData(),
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('user_id', sa.String(length=32), nullable=False),
        sa.Column('item_id', sa.String(length=64), nullable=False),
        sa.Column('rating', sa.Integer(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('rating BETWEEN 1 AND 5', name='ck_review_rating'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.Index('ix_reviews_item_id', 'item_id'),
        sa.Index('ix_reviews_user_id', 'user_id'),
        sa.UniqueConstraint('user_id', 'item_id', name='uq_reviews_user_item') if unique else
        sa.Index('ix_reviews_user_item', 'user_id', 'item_id'),
    )


def upgrade() -> None:
    if op.get_bind().dialect.name == 'sqlite':
        with op.batch_alter_table('reviews', recreate='always', copy_from=_reviews(unique=False)):
            pass
    else:   # PostgreSQL 은 이름 없는 UNIQUE 에 <표>_<칸>_key 이름을 붙인다
        op.drop_constraint('reviews_user_id_item_id_key', 'reviews', type_='unique')
        op.create_index('ix_reviews_user_item', 'reviews', ['user_id', 'item_id'], unique=False)


def downgrade() -> None:
    """같은 상품의 리뷰가 둘 이상이면 가장 최근 것만 남기고 되돌린다."""
    op.execute("DELETE FROM reviews WHERE id IN (SELECT r.id FROM reviews r JOIN reviews s "
               "ON s.user_id = r.user_id AND s.item_id = r.item_id AND "
               "(s.created_at > r.created_at OR (s.created_at = r.created_at AND s.id > r.id)))")
    if op.get_bind().dialect.name == 'sqlite':
        with op.batch_alter_table('reviews', recreate='always', copy_from=_reviews(unique=True)):
            pass
    else:
        op.drop_index('ix_reviews_user_item', 'reviews')
        op.create_unique_constraint('reviews_user_id_item_id_key', 'reviews', ['user_id', 'item_id'])
