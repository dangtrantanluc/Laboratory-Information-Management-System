"""Mã phiếu nhận mẫu và ngày hẹn trả — tách khỏi sample_flow_service (m56, trần kích thước).

Giữ nguyên tên hàm (có gạch dưới) để các chỗ đang gọi qua sample_flow_service không đổi.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.error_codes import ErrorCode
from app.core.exceptions import conflict
from app.models.sample_flow import SampleIntake


def _next_intake_code(db: Session) -> str:
    """Mã dự phòng khi nhân viên để trống ô "Mã số mẫu" — KHÔNG còn là đường mặc định.

    Lấy MAX(số thứ tự)+1 chứ không phải COUNT(*)+1: đếm bản ghi thì chỉ cần xoá một
    phiếu là mã kế tiếp trùng với mã đã cấp, và người dùng nhận 409 từ uq_intake_code
    mà không hiểu vì sao.
    """
    year = datetime.now(timezone.utc).year
    prefix = f"NM-{year}-"
    last = db.execute(
        select(SampleIntake.code).where(SampleIntake.code.like(f"{prefix}%"))
        .order_by(SampleIntake.code.desc()).limit(1)
    ).scalar_one_or_none()
    seq = 1
    if last:
        try:
            seq = int(last.rsplit("-", 1)[1]) + 1
        except (IndexError, ValueError):
            # Mã do người dùng tự đặt có thể không theo khuôn — bỏ qua, không để
            # một mã lạ làm hỏng đường sinh mã dự phòng.
            seq = 1
    return f"{prefix}{seq:04d}"


def _resolve_intake_code(
    db: Session, raw: Optional[str], *, exclude_id: Optional[uuid.UUID] = None
) -> str:
    """Chuẩn hoá mã phiếu do nhân viên nhập; bỏ trống thì sinh mã dự phòng.

    Kiểm trùng ở tầng service để trả 409 có thông báo tiếng Việt, thay vì để
    UniqueConstraint uq_intake_code nổ IntegrityError thành 500.
    """
    code = (raw or "").strip()
    if not code:
        return _next_intake_code(db)
    conds = [SampleIntake.code == code]
    if exclude_id is not None:
        conds.append(SampleIntake.id != exclude_id)
    dup = db.execute(select(SampleIntake.id).where(*conds)).scalar_one_or_none()
    if dup is not None:
        raise conflict(ErrorCode.DUPLICATE_CODE, f"Mã phiếu '{code}' đã tồn tại")
    return code


def _parse_due_date(raw: Optional[str]):
    """Chuyển ô "ngày hẹn trả" (text tự do) sang kiểu ngày, hoặc None (m39).

    Ô gốc `due_date` GIỮ NGUYÊN thứ nhân viên gõ — nó đã in ra phiếu. Cột `due_date_at`
    chỉ là bản so sánh được để tính quá hạn; không phân giải nổi ("cuối tháng 3") thì
    để None, KHÔNG đoán, vì một hạn sai âm thầm còn tệ hơn không có hạn.
    """
    s = (raw or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None
