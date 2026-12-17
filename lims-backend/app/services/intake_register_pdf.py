"""Sổ nhận mẫu BM 6.4/07/RIBE — xuất PDF khổ A4 ngang, dựng theo bản sổ đang dùng.

Mỗi phiếu nhận mẫu là MỘT hàng chính (mã số, khách hàng, liên hệ, số lượng, tên mẫu,
các ngày) và các HÀNG CON bên dưới: tên/ký hiệu mẫu | chỉ tiêu. Đầu mỗi trang lặp lại
khối tiêu đề và ô "Số trang: x / N" — N chỉ biết sau khi dàn trang xong nên số trang
được vẽ ở lượt lưu cuối (NumberedCanvas).

Nguồn hàng con, theo thứ tự ưu tiên:
  1. dòng mẫu trên phiếu BM 7.1.01 (m56) — đúng thứ khách ghi;
  2. phiếu cũ trước m56: các chỉ tiêu đã chuyển lab, gom theo tên mẫu;
  3. chỉ tiêu khách đặt (intake_items), gom theo tên mẫu;
  4. ô mô tả mẫu.
"""
import io
import os
from collections import OrderedDict
from datetime import date, datetime
from typing import Optional
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.concurrency import export_slot
from app.models.sample_flow import IntakeItem, IntakeSampleLine, SampleDispatch, SampleIntake
from app.models.test_report import TestReport

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
MAX_INTAKES = 5000
_ASSETS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")
_FONT_DIR = "/usr/share/fonts/truetype/dejavu"

# Độ rộng cột đo từ bản sổ gốc (px trên ảnh trang 1058 px) — quy ra tỉ lệ.
_COL_PX = (38, 50, 133, 137, 94, 82, 100, 85, 53, 83, 73, 64, 66)
_HEADERS = (
    "STT", "MÃ SỐ", "TÊN KHÁCH HÀNG", "ĐỊA CHỈ", "NGƯỜI LH", "SĐT", "EMAIL", "MST",
    "SL MẪU", "TÊN MẪU", "NGÀY NHẬN", "NGÀY TRẢ", "NGÀY HẸN",
)


def _fonts() -> tuple[str, str, str, str]:
    """(sans, sans-bold, serif, serif-bold) — DejaVu có đủ dấu tiếng Việt."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    names = {"VN": "DejaVuSans.ttf", "VN-Bold": "DejaVuSans-Bold.ttf",
             "VNSerif": "DejaVuSerif.ttf", "VNSerif-Bold": "DejaVuSerif-Bold.ttf"}
    try:
        for n, f in names.items():
            if n not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(n, os.path.join(_FONT_DIR, f)))
        return "VN", "VN-Bold", "VNSerif", "VNSerif-Bold"
    except Exception:  # noqa: BLE001 — thiếu font: vẫn xuất được, mất dấu
        return "Helvetica", "Helvetica-Bold", "Times-Roman", "Times-Bold"


def _d(v) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        v = v.astimezone(VN_TZ).date()
    return v.strftime("%d/%m/%Y") if isinstance(v, date) else str(v)


# ── Dữ liệu ───────────────────────────────────────────────────────
def _sub_rows(it: SampleIntake, lines, dispatches, items) -> list[tuple[str, str]]:
    if lines:
        return [(ln.sample_name, ln.tests or "") for ln in lines]
    for rows, name_of, test_of in (
        (dispatches, lambda r: r.sample_name, lambda r: r.chi_tieu),
        (items, lambda r: r.sample_name, lambda r: r.parameter_name),
    ):
        if rows:
            grouped: "OrderedDict[str, list[str]]" = OrderedDict()
            for r in rows:
                grouped.setdefault(name_of(r) or it.sample_type or it.description or "", []).append(test_of(r))
            return [(k, ", ".join(dict.fromkeys(v))) for k, v in grouped.items()]
    return [(it.description, "")] if it.description else []


def collect(
    db: Session, *, date_from: Optional[date], date_to: Optional[date], include_cancelled: bool,
) -> list[dict]:
    conds = []
    if date_from:
        conds.append(SampleIntake.received_at >= datetime.combine(date_from, datetime.min.time(), VN_TZ))
    if date_to:
        conds.append(SampleIntake.received_at < datetime.combine(date_to, datetime.max.time(), VN_TZ))
    if not include_cancelled:
        conds.append(SampleIntake.status != "cancelled")
    intakes = list(db.execute(
        select(SampleIntake).where(*conds)
        .order_by(SampleIntake.received_at, SampleIntake.code).limit(MAX_INTAKES)
    ).scalars())
    ids = [it.id for it in intakes]
    if not ids:
        return []

    def by_intake(model, order):
        out: dict = {}
        for r in db.execute(select(model).where(model.intake_id.in_(ids)).order_by(order)).scalars():
            out.setdefault(r.intake_id, []).append(r)
        return out

    lines = by_intake(IntakeSampleLine, IntakeSampleLine.sort_order)
    disp = by_intake(SampleDispatch, SampleDispatch.dispatched_at)
    items = by_intake(IntakeItem, IntakeItem.sort_order)
    returned: dict = {}
    for r in db.execute(
        select(TestReport).where(TestReport.intake_id.in_(ids), TestReport.status != "revoked")
    ).scalars():
        when = r.delivered_at or r.issued_at
        if when is not None:
            day = when.astimezone(VN_TZ).date() if isinstance(when, datetime) else when
            returned[r.intake_id] = min(returned.get(r.intake_id, day), day)

    out = []
    for it in intakes:
        ls = lines.get(it.id, [])
        sl = it.sample_count or sum((ln.quantity or 1) for ln in ls) or None
        out.append({
            "code": it.code, "customer": it.customer_name, "address": it.address,
            "contact": it.contact_person, "phone": it.phone, "email": it.email,
            "tax": it.tax_code, "count": sl,
            "sample_type": it.sample_type or (ls[0].sample_name if len(ls) == 1 else None)
            or it.description,
            "received": _d(it.received_at), "returned": _d(returned.get(it.id)),
            "due": it.due_date or "",
            "subs": _sub_rows(it, ls, disp.get(it.id, []), items.get(it.id, [])),
        })
    return out


# ── PDF ───────────────────────────────────────────────────────────
def render(rows: list[dict], *, title_note: str = "") -> bytes:
    with export_slot():
        return _render(rows, title_note)


def _render(rows: list[dict], title_note: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

    sans, sans_b, serif, serif_b = _fonts()
    page_w, page_h = landscape(A4)
    margin = 8 * mm
    head_h = 21 * mm
    usable = page_w - 2 * margin
    widths = [usable * px / sum(_COL_PX) for px in _COL_PX]

    def st(name, font, size, align=0, lead=None):
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=lead or size + 2, alignment=align)

    s_cell = st("c", sans, 7)
    s_cell_c = st("cc", sans, 7, TA_CENTER)
    s_bold = st("b", sans_b, 7)
    s_sub = st("s", sans, 8, lead=10)
    s_head = st("h", serif_b, 7.5, TA_CENTER, 9)

    def P(text, style=s_cell):
        return Paragraph(escape(str(text or "")).replace("\n", "<br/>"), style)

    data = [[P(h, s_head) for h in _HEADERS]]
    styles = [
        ("FONT", (0, 0), (-1, -1), sans, 7),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    grid = colors.HexColor("#555555")
    for i, r in enumerate(rows, start=1):
        y = len(data)
        data.append([
            P(i, s_cell_c), P(r["code"], s_bold), P(r["customer"], s_bold), P(r["address"]),
            P(r["contact"], s_cell_c), P(r["phone"], s_cell_c), P(r["email"], s_cell_c),
            P(r["tax"], s_cell_c), P(r["count"], s_cell_c), P(r["sample_type"], s_cell_c),
            P(r["received"], s_cell_c), P(r["returned"], s_cell_c), P(r["due"], s_cell_c),
        ])
        styles.append(("GRID", (0, y), (-1, y), 0.5, grid))
        styles.append(("BOTTOMPADDING", (0, y), (-1, y), 8))
        for name, tests in r["subs"]:
            y = len(data)
            data.append([""] + [P(name, s_sub), ""] + [P(tests, s_sub)] + [""] * 4 + [""] * 5)
            styles += [
                ("SPAN", (1, y), (2, y)), ("SPAN", (3, y), (7, y)), ("SPAN", (8, y), (12, y)),
                ("BOX", (0, y), (0, y), 0.5, grid), ("BOX", (1, y), (2, y), 0.5, grid),
                ("BOX", (3, y), (7, y), 0.5, grid), ("BOX", (8, y), (12, y), 0.5, grid),
                ("BOTTOMPADDING", (0, y), (-1, y), 14),
            ]
    if not rows:
        data.append([P("Không có phiếu nhận mẫu nào trong khoảng đã chọn.", s_sub)] + [""] * 12)
        styles += [("SPAN", (0, 1), (-1, 1)), ("BOX", (0, 1), (-1, 1), 0.5, grid)]

    table = Table(data, colWidths=widths, repeatRows=1, splitByRow=1)
    table.setStyle(TableStyle(styles))

    def draw_head(c, page: int, total: int):
        top = page_h - margin
        logo_w = 37 * mm
        box_w = 42 * mm
        c.setLineWidth(0.6)
        c.rect(margin + logo_w, top - head_h + 4 * mm, usable - logo_w - box_w, head_h - 4 * mm)
        for k, (f, x) in enumerate((("nlu-logo.png", 0), ("ribe-logo.jpeg", 17 * mm))):
            try:
                c.drawImage(os.path.join(_ASSETS, f), margin + x, top - 16 * mm,
                            width=16 * mm, height=16 * mm, preserveAspectRatio=True, mask="auto")
            except Exception:  # noqa: BLE001 — thiếu logo không chặn xuất sổ
                pass
        c.setFont(serif_b, 20)
        c.drawCentredString(margin + logo_w + (usable - logo_w - box_w) / 2, top - 10 * mm, "SỔ NHẬN MẪU")
        if title_note:
            c.setFont(serif, 8)
            c.drawCentredString(margin + logo_w + (usable - logo_w - box_w) / 2, top - 14.5 * mm, title_note)
        bx, rh = page_w - margin - box_w, 4.2 * mm
        info = ("Mã số: BM 6.4/07/RIBE", "Lần ban hành: 2", "Ngày ban hành: 02/06/2019",
                f"Số trang:  {page} / {total}")
        c.setFont(serif, 8)
        for k, t in enumerate(info):
            yy = top - (k + 1) * rh
            c.rect(bx, yy, box_w, rh)
            c.drawString(bx + 1.2 * mm, yy + 1.2 * mm, t)

    class NumberedCanvas(rl_canvas.Canvas):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._pages)
            for n, state in enumerate(self._pages, start=1):
                self.__dict__.update(state)
                draw_head(self, n, total)
                super().showPage()
            super().save()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=landscape(A4), leftMargin=margin, rightMargin=margin,
        topMargin=margin + head_h + 1 * mm, bottomMargin=margin,
        title="Sổ nhận mẫu BM 6.4/07/RIBE", author="RIBE LIMS",
    )
    doc.build([table], canvasmaker=NumberedCanvas)
    return buf.getvalue()
