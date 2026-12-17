"""Đủ trường phiếu nhận mẫu BM 7.1.01 (m56) — dòng mẫu, ô tick, lệ phí; bước có thể quay lại.

Tách khỏi sample_flow_service (đã chạm trần kích thước) theo đúng ranh giới nội dung:
file này trả lời "trên tờ phiếu giấy có gì", sample_flow_service lo vòng chuyển lab.
"""
import re
import uuid
from decimal import Decimal
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.error_codes import ErrorCode
from app.core.exceptions import AppException
from app.models.audit_log import AuditLog
from app.models.quotation import Quotation
from app.models.sample_flow import IntakeSampleLine, SampleIntake

# Trường cột thường của phiếu mà PATCH /intakes/{id} được ghi (ngoài danh sách gốc).
FORM_FIELDS = (
    "sample_type", "form_options", "fax", "invoice_info", "mail_address",
    "recipient_info", "fee_amount", "advance_amount",
)

_FLOW = ("received", "quoted", "quote_accepted", "paid", "dispatched", "completed")


def _money(v: Optional[str], label: str) -> Optional[Decimal]:
    """Tiền VNĐ gõ tay: chấp nhận "2.160.000", "2,160,000", "2160000"."""
    if v is None or not str(v).strip():
        return None
    raw = re.sub(r"[\s.,]", "", str(v))
    if not raw.isdigit():
        raise AppException(ErrorCode.VALIDATION_ERROR, f"{label} không hợp lệ: {v}", 400)
    return Decimal(raw)


def prepare(fields: dict) -> tuple[dict, Optional[list[dict]]]:
    """Chuẩn hoá phần BM 7.1.01 của body tạo/sửa phiếu. Trả (fields, sample_lines|None).

    Ghi đồng bộ hai cột cũ `result_language` / `return_method` từ ô tick đầu tiên —
    module phiếu kết quả (m46) đang đọc chúng.
    """
    fields = dict(fields)
    lines = fields.pop("sample_lines", None)
    for k, label in (("fee_amount", "Lệ phí"), ("advance_amount", "Số tiền ứng trước")):
        if k in fields:
            fields[k] = _money(fields[k], label)
    if "form_options" in fields:
        opts = fields["form_options"] or {}
        if not opts.get("method_by") or "other" not in opts["method_by"]:
            opts["method_other"] = None
        fields["form_options"] = opts
        langs, rets = opts.get("result_languages") or [], opts.get("return_methods") or []
        fields["result_language"] = langs[0] if langs else None
        fields["return_method"] = rets[0] if rets else None
    if lines is not None:
        lines = [ln for ln in lines if (ln.get("sample_name") or "").strip()]
    return fields, lines


def replace_lines(db: Session, intake_id: uuid.UUID, lines: list[dict]) -> None:
    """Thay toàn bộ bảng mẫu — form sửa gửi cả bảng, không vá từng dòng."""
    db.execute(delete(IntakeSampleLine).where(IntakeSampleLine.intake_id == intake_id))
    for i, ln in enumerate(lines):
        db.add(IntakeSampleLine(
            intake_id=intake_id, sort_order=i,
            sample_name=ln["sample_name"].strip(), quantity=ln.get("quantity"),
            tests=(ln.get("tests") or "").strip() or None,
            method=(ln.get("method") or "").strip() or None,
            description=(ln.get("description") or "").strip() or None,
        ))


def list_lines(db: Session, intake_id: uuid.UUID) -> list[IntakeSampleLine]:
    return list(db.execute(
        select(IntakeSampleLine).where(IntakeSampleLine.intake_id == intake_id)
        .order_by(IntakeSampleLine.sort_order)
    ).scalars())


def _s(v: Optional[Decimal]) -> Optional[str]:
    return str(int(v)) if v is not None and v == v.to_integral() else (str(v) if v is not None else None)


def serialize(db: Session, it: SampleIntake) -> dict:
    remaining = None
    if it.fee_amount is not None:
        remaining = it.fee_amount - (it.advance_amount or Decimal(0))
    return {
        "sample_type": it.sample_type,
        "form_options": it.form_options or {},
        "fax": it.fax,
        "invoice_info": it.invoice_info,
        "mail_address": it.mail_address,
        "recipient_info": it.recipient_info,
        "fee_amount": _s(it.fee_amount),
        "advance_amount": _s(it.advance_amount),
        "remaining_amount": _s(remaining),
        "sample_lines": [
            {"id": ln.id, "sample_name": ln.sample_name, "quantity": ln.quantity,
             "tests": ln.tests, "method": ln.method, "description": ln.description}
            for ln in list_lines(db, it.id)
        ],
    }


# ── Bước có thể quay lại ─────────────────────────────────────────
def _status_before_dispatch(db: Session, it: SampleIntake) -> str:
    """Phiếu nhảy sang 'dispatched' NGẦM khi giao chỉ tiêu đầu tiên (không có vết
    chuyển trạng thái), nên suy bước trước từ dữ liệu thật của phiếu."""
    if it.payment_status in ("paid", "waived"):
        return "paid"
    statuses = set(db.execute(
        select(Quotation.status).where(Quotation.intake_id == it.id)
    ).scalars())
    if "accepted" in statuses:
        return "quote_accepted"
    if "sent" in statuses:
        return "quoted"
    return "received"


def previous_status(db: Session, it: SampleIntake) -> Optional[str]:
    """Bước mà nút "Quay lại bước trước" sẽ đưa phiếu về; None = không lùi được."""
    if it.status == "received":
        return None
    if it.status == "completed":
        return "dispatched"
    if it.status == "dispatched":
        return _status_before_dispatch(db, it)
    # Các bước còn lại đi qua POST /status nên có vết trong audit_log.
    rows = db.execute(
        select(AuditLog.detail).where(
            AuditLog.resource == "sample_intake", AuditLog.resource_id == it.id,
            AuditLog.action == "INTAKE_STATUS_CHANGE",
        ).order_by(AuditLog.at.desc()).limit(50)
    ).scalars()
    for d in rows:
        if d and d.get("to") == it.status and d.get("from"):
            return d["from"]
    if it.status in _FLOW:
        return _FLOW[_FLOW.index(it.status) - 1]
    return "received"
