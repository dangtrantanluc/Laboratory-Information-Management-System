"""m56 — Phiếu nhận mẫu đủ trường BM 7.1.01 + dòng mẫu + sổ nhận mẫu BM 6.4/07.

Trước m56 phiếu chỉ có MỘT ô "Mô tả mẫu", và bản in đặt nội dung ô đó vào cột
"Tên mẫu" — hai khái niệm khác nhau bị gộp làm một. Biểu mẫu giấy tách rõ:

- `sample_type`  — tên/loại mẫu chung của phiếu ("Hạt giống", "Mẫu đất"); đây là cột
  TÊN MẪU của Sổ nhận mẫu BM 6.4/07.
- `intake_sample_lines` — từng dòng của bảng trên BM 7.1.01: tên mẫu (kèm ký hiệu
  khách ghi), số lượng, chỉ tiêu kiểm nghiệm, phương pháp thử, mô tả mẫu. Sổ nhận mẫu
  in mỗi dòng này thành một hàng con dưới phiếu.
- `description` giữ nguyên, nghĩa đúng là MÔ TẢ MẪU chung (tình trạng, bao bì…).

Các ô tick trên phiếu (phương pháp của ai, nhà thầu phụ, ngôn ngữ phiếu kết quả, cách
trả kết quả, nhận lại mẫu) nằm trong `form_options` (JSONB, kiểm kiểu ở schema). Hai
cột cũ `result_language` / `return_method` vẫn được ghi đồng bộ (giá trị đầu tiên) vì
module phiếu kết quả m46 đang đọc chúng.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "1718870400055"
down_revision: str = "1718870400054"
branch_labels = None
depends_on = None

_COLS = (
    ("sample_type", sa.String(255)),
    ("fax", sa.String(50)),
    ("invoice_info", sa.Text()),
    ("mail_address", sa.String(500)),
    ("recipient_info", sa.String(255)),
    ("fee_amount", sa.Numeric(14, 2)),
    ("advance_amount", sa.Numeric(14, 2)),
)


def upgrade() -> None:
    for name, type_ in _COLS:
        op.add_column("sample_intakes", sa.Column(name, type_, nullable=True))
    op.add_column(
        "sample_intakes",
        sa.Column(
            "form_options", postgresql.JSONB(), nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.create_check_constraint(
        "ck_intake_fee_nonneg", "sample_intakes",
        "(fee_amount IS NULL OR fee_amount >= 0) AND "
        "(advance_amount IS NULL OR advance_amount >= 0)",
    )

    op.create_table(
        "intake_sample_lines",
        sa.Column(
            "id", postgresql.UUID(as_uuid=True), primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "intake_id", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sample_intakes.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("sample_name", sa.String(500), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=True),
        sa.Column("tests", sa.Text(), nullable=True),
        sa.Column("method", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "created_at", postgresql.TIMESTAMP(timezone=True), nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("quantity IS NULL OR quantity >= 1", name="ck_isl_quantity"),
        sa.CheckConstraint("length(btrim(sample_name)) > 0", name="ck_isl_name"),
    )
    op.create_index("ix_isl_intake", "intake_sample_lines", ["intake_id", "sort_order"])


def downgrade() -> None:
    op.drop_index("ix_isl_intake", table_name="intake_sample_lines")
    op.drop_table("intake_sample_lines")
    op.drop_constraint("ck_intake_fee_nonneg", "sample_intakes", type_="check")
    op.drop_column("sample_intakes", "form_options")
    for name, _ in reversed(_COLS):
        op.drop_column("sample_intakes", name)
