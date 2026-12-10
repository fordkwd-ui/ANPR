from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0002_vehicle_type_and_image_keys"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_cols = {col["name"] for col in inspector.get_columns("detections")}

    with op.batch_alter_table("detections") as batch_op:
        if "vehicle_type_confidence" not in existing_cols:
            batch_op.add_column(sa.Column("vehicle_type_confidence", sa.Float(), nullable=True))
        if "plate_image_key" not in existing_cols:
            batch_op.add_column(sa.Column("plate_image_key", sa.String(length=255), nullable=True))
        if "vehicle_image_key" not in existing_cols:
            batch_op.add_column(sa.Column("vehicle_image_key", sa.String(length=255), nullable=True))

def downgrade() -> None:
    with op.batch_alter_table("detections") as batch_op:
        batch_op.drop_column("vehicle_image_key")
        batch_op.drop_column("plate_image_key")
        batch_op.drop_column("vehicle_type_confidence")
