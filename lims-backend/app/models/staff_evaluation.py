"""Models Đánh giá, xếp loại chất lượng viên chức (dùng nội bộ Viện) — m55.

Xem docstring migration m55 và quy tắc tính ở app/services/staff_eval_scoring.py.
"""
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, SmallInteger, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base

# Mã nội bộ của 4 mức xếp loại (NĐ 233/2026 Điều 12 / NĐ 90/2020).
CLASSES = ("excellent", "good", "pass", "fail")
CLASS_LABELS = {
    "excellent": "Hoàn thành xuất sắc nhiệm vụ",
    "good": "Hoàn thành tốt nhiệm vụ",
    "pass": "Hoàn thành nhiệm vụ",
    "fail": "Không hoàn thành nhiệm vụ",
}
FORM_STATUS_LABELS = {
    "draft": "Đang tự đánh giá",
    "submitted": "Đã nộp — chờ Hội đồng",
    "returned": "Bị trả lại",
    "reviewed": "Hội đồng đã chấm",
    "finalized": "Đã chốt",
}
SELF_EDITABLE = ("draft", "returned")
COUNCIL_EDITABLE = ("submitted", "reviewed")

# Các ô tự đánh giá của phiếu ĐGPL theo NĐ 90/2020 (mục I, II) — khoá JSONB `nd90`.
ND90_FIELDS = (
    "political", "ethics", "manner", "discipline", "task_result", "service_attitude",
    "manager_unit_result", "manager_leadership", "manager_unity",  # chỉ viên chức quản lý
    "self_review",  # II.1 tự nhận xét ưu, khuyết điểm
)


def _ts():
    return mapped_column(TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"))


def _pk():
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))


class EvalTemplate(Base):
    __tablename__ = "eval_templates"

    id: Mapped[uuid.UUID] = _pk()
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    job_groups: Mapped[str | None] = mapped_column(String(255), nullable=True)
    bonus_max: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, server_default=text("0"))
    source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = _ts()


class EvalTemplateGroup(Base):
    __tablename__ = "eval_template_groups"

    id: Mapped[uuid.UUID] = _pk()
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_templates.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    max_points: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))


class EvalTemplateCriterion(Base):
    __tablename__ = "eval_template_criteria"

    id: Mapped[uuid.UUID] = _pk()
    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_template_groups.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    max_points: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))


class EvalTemplateLevel(Base):
    __tablename__ = "eval_template_levels"

    id: Mapped[uuid.UUID] = _pk()
    criterion_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_template_criteria.id", ondelete="CASCADE"),
        nullable=False,
    )
    label: Mapped[str] = mapped_column(Text, nullable=False)
    points: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))


class EvalPeriod(Base):
    __tablename__ = "eval_periods"

    id: Mapped[uuid.UUID] = _pk()
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_templates.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default=text("'open'"))
    self_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    council_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    excellent_quota_pct: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default=text("20")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    locked_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    locked_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[datetime] = _ts()
    updated_at: Mapped[datetime] = _ts()


class EvalPeriodCouncil(Base):
    __tablename__ = "eval_period_council"

    period_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_periods.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )


class EvalForm(Base):
    __tablename__ = "eval_forms"

    id: Mapped[uuid.UUID] = _pk()
    period_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_periods.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_templates.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default=text("'draft'"))
    # Bản chụp thông tin hành chính lúc lập phiếu — phiếu đã in không đổi theo hồ sơ.
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    staff_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    department_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_manager: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    months_worked: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("12"))
    part_year_excused: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    discipline: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    discipline_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    coefficient: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False, server_default=text("1"))
    coefficient_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    self_class: Mapped[str | None] = mapped_column(String(12), nullable=True)
    unit_class: Mapped[str | None] = mapped_column(String(12), nullable=True)
    unit_class_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    nd90: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    council_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    return_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    finalized_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    finalized_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    created_at: Mapped[datetime] = _ts()
    updated_at: Mapped[datetime] = _ts()


class EvalFormItem(Base):
    __tablename__ = "eval_form_items"

    id: Mapped[uuid.UUID] = _pk()
    form_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_forms.id", ondelete="CASCADE"), nullable=False
    )
    criterion_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_template_criteria.id", ondelete="RESTRICT"),
        nullable=False,
    )
    self_level_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_template_levels.id", ondelete="RESTRICT"), nullable=True
    )
    council_level_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_template_levels.id", ondelete="RESTRICT"), nullable=True
    )


class EvalBonusItem(Base):
    __tablename__ = "eval_bonus_items"

    id: Mapped[uuid.UUID] = _pk()
    form_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("eval_forms.id", ondelete="CASCADE"), nullable=False
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    self_points: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, server_default=text("0"))
    council_points: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))
