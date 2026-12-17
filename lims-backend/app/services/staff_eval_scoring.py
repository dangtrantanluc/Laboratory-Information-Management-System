"""Quy tắc tính điểm và xếp loại — Đánh giá chất lượng viên chức (nội bộ Viện), m55.

CĂN CỨ
- Nghị định 233/2026/NĐ-CP (hiệu lực 01/7/2026), Điều 12: thang 100 điểm, 4 mức —
  Hoàn thành xuất sắc ≥ 90; Hoàn thành tốt 70 đến dưới 90; Hoàn thành 50 đến dưới 70;
  Không hoàn thành < 50 hoặc rơi vào các trường hợp bị chặn (khoản 4). Khoản 5 giao việc
  phân bổ điểm từng tiêu chí cho quy chế đơn vị — ở đây là bộ tiêu chí của Trường.
- Điều 12 khoản 6: số "Hoàn thành xuất sắc" không quá 20% số "Hoàn thành tốt" trong cùng
  đơn vị VÀ từng nhóm viên chức có nhiệm vụ tương đồng (≤ 25% nếu đơn vị được công nhận
  hoàn thành xuất sắc).
- Điều 14: làm việc chưa đủ 6 tháng trong năm thì không xếp loại, trừ nghỉ ốm, thai sản
  theo luật BHXH (xếp theo thời gian làm việc thực tế).

QUY TẮC (theo thứ tự tính)
1. Điểm ban đầu   = tổng điểm của mức được chọn ở từng tiêu chí (tối đa 100).
2. Điểm cộng      = tổng các khoản cộng, KHÔNG vượt trần của mẫu (Mẫu 5.2: 6 điểm).
3. Tổng điểm đánh giá = min(100, ban đầu + cộng). Thang của Nghị định là 100 điểm.
4. Tổng điểm cuối = tổng × hệ số điều chỉnh. Hệ số mặc định 1; chỉ Hội đồng đặt, trong
   khoảng (0; 1], và khác 1 thì BẮT BUỘC ghi lý do (dùng khi có tình tiết làm giảm kết quả
   mà bộ tiêu chí chưa phản ánh hết).
5. Làm tròn MỘT LẦN, ở bước cuối, đến 1 chữ số thập phân, kiểu nửa lên (ROUND_HALF_UP).
   Hệ thống của Trường làm tròn ở bước trung gian nên cùng một phiếu hiện "Tổng điểm đánh
   giá" 77,0 ở cột cá nhân và 76,9 ở cột Hội đồng; làm tròn một lần thì hai cột không bao
   giờ lệch vì làm tròn.
6. Gợi ý xếp loại theo tổng điểm cuối (mục "Căn cứ"), trừ khi:
   - có kỷ luật từ khiển trách trở lên / kết luận suy thoái trong năm → Không hoàn thành;
   - làm việc dưới 6 tháng mà không thuộc trường hợp được miễn → Không xếp loại.
7. Viện ĐỀ XUẤT xếp loại không được CAO hơn mức gợi ý theo điểm (được thấp hơn, kèm lý
   do — vd để giữ trong tỷ lệ). Kết quả chính thức vẫn do Trường quyết định.
8. Tỷ lệ: trong một kỳ, mỗi nhóm nhiệm vụ tương đồng (= mỗi bộ tiêu chí), số đề xuất
   Hoàn thành xuất sắc ≤ floor(tỷ lệ% × số đề xuất Hoàn thành tốt). Chưa đạt thì không
   chốt kỳ được.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Optional

SCALE_MAX = Decimal("100")
MIN_MONTHS = 6
CLASS_ORDER = {"fail": 0, "pass": 1, "good": 2, "excellent": 3}
THRESHOLDS = (
    (Decimal("90"), "excellent"),
    (Decimal("70"), "good"),
    (Decimal("50"), "pass"),
)


def d(x) -> Decimal:
    return x if isinstance(x, Decimal) else Decimal(str(x))


def fmt(x) -> str:
    """Hiển thị: bỏ số 0 thừa nhưng giữ ít nhất 1 chữ số thập phân (74.90 → "74.9",
    13.00 → "13.0", 2.25 → "2.25"). Chỉ để HIỂN THỊ — giá trị tính toán không đổi."""
    n = d(x).normalize()
    return f"{n:.1f}" if n.as_tuple().exponent >= -1 else format(n, "f")


def round1(x: Decimal) -> Decimal:
    return d(x).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class SideScore:
    """Điểm của MỘT cột (cá nhân tự chấm hoặc Hội đồng)."""
    groups: dict  # mã nhóm → tổng điểm nhóm (chưa làm tròn)
    base: Decimal  # điểm ban đầu
    bonus: Decimal  # điểm cộng sau khi áp trần
    total: Decimal  # tổng điểm đánh giá (≤ 100)
    final: Decimal  # tổng điểm cuối, đã làm tròn 1 chữ số
    complete: bool  # đã chọn mức cho MỌI tiêu chí chưa


def side_score(
    group_points: dict, *, bonus_raw: Decimal, bonus_max: Decimal, coefficient: Decimal,
    complete: bool,
) -> SideScore:
    base = sum((d(v) for v in group_points.values()), Decimal("0"))
    bonus = min(d(bonus_raw), d(bonus_max))
    total = min(SCALE_MAX, base + bonus)
    return SideScore(
        groups={k: d(v) for k, v in group_points.items()},
        base=base,
        bonus=bonus,
        total=total,
        final=round1(total * d(coefficient)),
        complete=complete,
    )


def class_by_score(score: Decimal) -> str:
    for threshold, cls in THRESHOLDS:
        if score >= threshold:
            return cls
    return "fail"


def suggest_class(
    final: Decimal, *, discipline: bool, months_worked: int, part_year_excused: bool,
) -> tuple[Optional[str], str]:
    """(mức gợi ý | None = không xếp loại, lý do hiển thị)."""
    if discipline:
        return "fail", "Có kỷ luật / kết luận vi phạm trong năm (NĐ 233/2026 Đ12 k4)"
    if months_worked < MIN_MONTHS and not part_year_excused:
        return None, f"Làm việc {months_worked} tháng < {MIN_MONTHS} tháng (NĐ 233/2026 Đ14 k1)"
    return class_by_score(final), f"Theo tổng điểm cuối {final}"


def unit_class_error(unit_class: Optional[str], suggested: Optional[str]) -> Optional[str]:
    """Lỗi nếu Viện đề xuất CAO hơn mức gợi ý theo điểm."""
    if unit_class is None:
        return None
    if suggested is None:
        return "Viên chức thuộc trường hợp không xếp loại — để trống mức đề xuất"
    if CLASS_ORDER[unit_class] > CLASS_ORDER[suggested]:
        return "Mức đề xuất không được cao hơn mức gợi ý theo điểm"
    return None


@dataclass(frozen=True)
class QuotaStatus:
    excellent: int
    good: int
    allowed: int
    ok: bool


def quota(classes: Iterable[Optional[str]], pct: int) -> QuotaStatus:
    cls = list(classes)
    n_exc = sum(1 for c in cls if c == "excellent")
    n_good = sum(1 for c in cls if c == "good")
    allowed = (n_good * pct) // 100
    return QuotaStatus(excellent=n_exc, good=n_good, allowed=allowed, ok=n_exc <= allowed)
