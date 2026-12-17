"""Quản lý kỳ đánh giá, tổng hợp toàn Viện, khoá kỳ, xuất Excel — m55.

Tỷ lệ "Hoàn thành xuất sắc" kiểm theo TỪNG bộ tiêu chí trong kỳ (= nhóm viên chức có
nhiệm vụ tương đồng, NĐ 233/2026 Đ12 k6). Không chốt kỳ khi còn vượt tỷ lệ, còn phiếu
chưa chốt, hoặc có người chưa lập phiếu mà chưa được ghi nhận.
"""
from __future__ import annotations

import io
import uuid
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.concurrency import export_slot
from app.core.deps import CurrentUser
from app.core.error_codes import ErrorCode
from app.core.exceptions import AppException, conflict, forbidden, not_found
from app.models.department import Department
from app.models.staff_evaluation import (
    CLASS_LABELS, FORM_STATUS_LABELS, EvalForm, EvalPeriod, EvalPeriodCouncil, EvalTemplate,
)
from app.models.user import User
from app.services import audit_service
from app.services import staff_eval_scoring as sc
from app.services import staff_eval_service as svc


def _invalid(msg: str) -> AppException:
    return AppException(ErrorCode.VALIDATION_ERROR, msg, 422)


def _require_manage(db: Session, user: CurrentUser) -> None:
    if not svc.can_manage(db, user):
        raise forbidden("Chỉ Văn phòng / quản trị quản lý kỳ đánh giá")


# ── Bộ tiêu chí ───────────────────────────────────────────────────
def list_templates(db: Session) -> list:
    return [svc._template_out(t) for t in db.execute(
        select(EvalTemplate).where(EvalTemplate.is_active).order_by(EvalTemplate.code)
    ).scalars()]


def get_template(db: Session, template_id: uuid.UUID) -> dict:
    tree = svc.template_tree(db, template_id)
    return {
        **svc._template_out(tree["template"]),
        "groups": [{
            "id": g.id, "code": g.code, "title": g.title, "max_points": str(g.max_points),
            "criteria": [{
                "id": c.id, "code": c.code, "title": c.title, "max_points": str(c.max_points),
                "hint": c.hint,
                "levels": [{"id": lv.id, "label": lv.label, "points": str(lv.points),
                            "hint": lv.hint} for lv in levels],
            } for c, levels in crits],
        } for g, crits in tree["groups"]],
    }


# ── Kỳ đánh giá ───────────────────────────────────────────────────
def _period_out(db: Session, user: CurrentUser, p: EvalPeriod) -> dict:
    council = db.execute(
        select(User.id, User.full_name).join(EvalPeriodCouncil, EvalPeriodCouncil.user_id == User.id)
        .where(EvalPeriodCouncil.period_id == p.id).order_by(User.full_name)
    ).all()
    t = db.get(EvalTemplate, p.template_id)
    return {
        "id": p.id, "year": p.year, "title": p.title, "status": p.status,
        "template": svc._template_out(t),
        "self_deadline": p.self_deadline, "council_deadline": p.council_deadline,
        "excellent_quota_pct": p.excellent_quota_pct,
        "council": [{"id": uid, "full_name": name} for uid, name in council],
        "locked_at": p.locked_at,
        "can_manage": svc.can_manage(db, user),
        "can_view_all": svc.can_view_all(db, user, p.id),
        "can_finalize": svc.can_finalize(db, user),
    }


def list_periods(db: Session, *, user: CurrentUser) -> list:
    return [_period_out(db, user, p) for p in db.execute(
        select(EvalPeriod).order_by(EvalPeriod.year.desc())
    ).scalars()]


def _apply(db: Session, p: EvalPeriod, body: dict) -> None:
    if body.get("title") is not None:
        p.title = body["title"].strip() or p.title
    if body.get("template_id") is not None:
        if db.get(EvalTemplate, body["template_id"]) is None:
            raise _invalid("Bộ tiêu chí không tồn tại")
        if p.id and db.execute(select(EvalForm.id).where(EvalForm.period_id == p.id)).first() \
                and body["template_id"] != p.template_id:
            raise _invalid("Kỳ đã có phiếu — không đổi bộ tiêu chí được")
        p.template_id = body["template_id"]
    for k in ("self_deadline", "council_deadline"):
        if k in body:
            setattr(p, k, body[k])
    if body.get("excellent_quota_pct") is not None:
        pct = int(body["excellent_quota_pct"])
        if pct not in (20, 25):
            raise _invalid("Tỷ lệ Hoàn thành xuất sắc là 20% (hoặc 25% nếu Viện được công nhận "
                           "hoàn thành xuất sắc) — NĐ 233/2026 Đ12 k6")
        p.excellent_quota_pct = pct
    if body.get("council_user_ids") is not None:
        ids = list(dict.fromkeys(body["council_user_ids"]))
        found = set(db.execute(select(User.id).where(User.id.in_(ids or [None]))).scalars())
        if len(found) != len(ids):
            raise _invalid("Có thành viên Hội đồng không tồn tại")
        db.flush()
        db.query(EvalPeriodCouncil).filter(EvalPeriodCouncil.period_id == p.id).delete()
        for uid in ids:
            db.add(EvalPeriodCouncil(period_id=p.id, user_id=uid))


def create_period(
    db: Session, *, user: CurrentUser, body: dict, correlation_id: Optional[str], ip: Optional[str],
) -> dict:
    _require_manage(db, user)
    year = int(body["year"])
    p = EvalPeriod(year=year, title=(body.get("title") or f"Đánh giá, xếp loại năm {year}").strip(),
                   template_id=body["template_id"], created_by=user.id)
    if db.get(EvalTemplate, p.template_id) is None:
        raise _invalid("Bộ tiêu chí không tồn tại")
    db.add(p)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise conflict(ErrorCode.CONFLICT, f"Đã có kỳ đánh giá năm {year}") from None
    _apply(db, p, {k: v for k, v in body.items() if k not in ("year", "title", "template_id")})
    audit_service.log_action(
        db, action="STAFF_EVAL_PERIOD_CREATE", resource=svc.RESOURCE, user_id=user.id,
        resource_id=p.id, correlation_id=correlation_id, ip=ip, detail={"year": year},
    )
    db.commit()
    db.refresh(p)
    return _period_out(db, user, p)


def update_period(
    db: Session, *, user: CurrentUser, period_id: uuid.UUID, body: dict,
    correlation_id: Optional[str], ip: Optional[str],
) -> dict:
    _require_manage(db, user)
    p = db.get(EvalPeriod, period_id)
    if p is None:
        raise not_found("Không tìm thấy kỳ đánh giá")
    if p.status == "locked":
        raise conflict(ErrorCode.INVALID_STATE, "Kỳ đã khoá")
    _apply(db, p, body)
    p.updated_at = datetime.now(timezone.utc)
    audit_service.log_action(
        db, action="STAFF_EVAL_PERIOD_UPDATE", resource=svc.RESOURCE, user_id=user.id,
        resource_id=p.id, correlation_id=correlation_id, ip=ip,
        detail={k: str(v) for k, v in body.items()},
    )
    db.commit()
    db.refresh(p)
    return _period_out(db, user, p)


# ── Tổng hợp toàn Viện ────────────────────────────────────────────
def _eligible_users(db: Session) -> list:
    """Người phải đánh giá: mọi tài khoản đang hoạt động trừ tài khoản quản trị hệ thống."""
    return db.execute(
        select(User).where(User.status == "active", User.role != "admin").order_by(User.full_name)
    ).scalars().all()


def overview(db: Session, *, user: CurrentUser, period_id: uuid.UUID) -> dict:
    p = db.get(EvalPeriod, period_id)
    if p is None:
        raise not_found("Không tìm thấy kỳ đánh giá")
    if not svc.can_view_all(db, user, p.id):
        raise forbidden("Bạn không xem được tổng hợp đánh giá của Viện")
    forms = {f.user_id: f for f in db.execute(
        select(EvalForm).where(EvalForm.period_id == p.id)
    ).scalars()}
    depts = dict(db.execute(select(Department.id, Department.name)).all())
    rows, by_template = [], {}
    users = {u.id: u for u in _eligible_users(db)}
    for uid in forms:  # người đã lập phiếu nhưng nay bị khoá / là admin vẫn phải hiện
        if uid not in users:
            users[uid] = db.get(User, uid)
    for u in sorted(users.values(), key=lambda x: x.full_name):
        f = forms.get(u.id)
        if f is None:
            rows.append({
                "user_id": u.id, "full_name": u.full_name,
                "department_name": depts.get(u.department_id), "form_id": None,
                "status": None, "status_label": "Chưa lập phiếu",
            })
            continue
        r = svc.compute(db, f)
        by_template.setdefault(f.template_id, []).append(f.unit_class)
        rows.append({
            "user_id": u.id, "full_name": f.full_name, "department_name": f.department_name,
            "form_id": f.id, "status": f.status, "status_label": FORM_STATUS_LABELS[f.status],
            "self_final": sc.fmt(r["self"].final) if r["self"].complete else None,
            "council_final": sc.fmt(r["council"].final) if r["council"].complete else None,
            "bonus": sc.fmt(r["council"].bonus), "coefficient": str(f.coefficient),
            "self_class": f.self_class, "suggested_class": r["suggested"],
            "unit_class": f.unit_class,
        })
    quotas = []
    for tid, classes in by_template.items():
        q = sc.quota(classes, p.excellent_quota_pct)
        t = db.get(EvalTemplate, tid)
        quotas.append({"template": svc._template_out(t), "excellent": q.excellent,
                       "good": q.good, "allowed": q.allowed, "ok": q.ok})
    missing = [r for r in rows if r["form_id"] is None]
    not_final = [r for r in rows if r["status"] not in (None, "finalized")]
    return {
        "period": _period_out(db, user, p),
        "rows": rows,
        "quotas": quotas,
        "class_labels": CLASS_LABELS,
        "counts": {
            "total": len(rows), "missing": len(missing), "not_finalized": len(not_final),
            "finalized": sum(1 for r in rows if r["status"] == "finalized"),
        },
        "can_lock": p.status == "open" and svc.can_finalize(db, user) and not not_final
        and all(q["ok"] for q in quotas),
    }


def lock_period(
    db: Session, *, user: CurrentUser, period_id: uuid.UUID, unlock: bool,
    correlation_id: Optional[str], ip: Optional[str], allow_missing: bool = False,
) -> dict:
    if not svc.can_finalize(db, user):
        raise forbidden("Chỉ lãnh đạo Viện khoá kỳ đánh giá")
    detail: dict = {}
    p = db.execute(select(EvalPeriod).where(EvalPeriod.id == period_id).with_for_update()).scalar_one_or_none()
    if p is None:
        raise not_found("Không tìm thấy kỳ đánh giá")
    if unlock:
        if p.status != "locked":
            raise conflict(ErrorCode.INVALID_STATE_TRANSITION, "Kỳ chưa khoá")
        p.status, p.locked_by, p.locked_at = "open", None, None
    else:
        if p.status == "locked":
            raise conflict(ErrorCode.INVALID_STATE_TRANSITION, "Kỳ đã khoá")
        ov = overview(db, user=user, period_id=p.id)
        if ov["counts"]["not_finalized"]:
            raise _invalid(f"Còn {ov['counts']['not_finalized']} phiếu chưa chốt")
        missing = [r["full_name"] for r in ov["rows"] if r["form_id"] is None]
        if missing and not allow_missing:
            shown = ", ".join(missing[:5]) + (f" và {len(missing) - 5} người khác" if len(missing) > 5 else "")
            raise _invalid(
                f"Còn {len(missing)} người chưa lập phiếu ({shown}). "
                "Xác nhận khoá kỳ nếu những người này không thuộc diện đánh giá năm nay."
            )
        detail["skipped"] = missing
        bad = [q for q in ov["quotas"] if not q["ok"]]
        if bad:
            q = bad[0]
            raise _invalid(
                f"Vượt tỷ lệ Hoàn thành xuất sắc ({q['template']['name']}): {q['excellent']} người, "
                f"tối đa {q['allowed']} ({p.excellent_quota_pct}% của {q['good']} người Hoàn thành tốt)"
            )
        p.status, p.locked_by, p.locked_at = "locked", user.id, datetime.now(timezone.utc)
    p.updated_at = datetime.now(timezone.utc)
    audit_service.log_action(
        db, action="STAFF_EVAL_PERIOD_UNLOCK" if unlock else "STAFF_EVAL_PERIOD_LOCK",
        resource=svc.RESOURCE, user_id=user.id, resource_id=p.id,
        correlation_id=correlation_id, ip=ip, detail={"year": p.year, **detail},
    )
    db.commit()
    db.refresh(p)
    return _period_out(db, user, p)


# ── Xuất Excel ────────────────────────────────────────────────────
def export_xlsx(
    db: Session, *, user: CurrentUser, period_id: uuid.UUID,
    correlation_id: Optional[str], ip: Optional[str],
) -> tuple[bytes, str]:
    """Sheet 1: tổng hợp từng người. Sheet 2: mức Hội đồng chấm từng tiêu chí — để nhập
    lên hệ thống của Trường mà không phải mở từng phiếu."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    ov = overview(db, user=user, period_id=period_id)
    p = db.get(EvalPeriod, period_id)
    with export_slot():
        thin = Side(style="thin")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        head_font = Font(name="Times New Roman", size=12, bold=True, color="FFFFFF")
        head_fill = PatternFill("solid", fgColor="2E7D32")
        body = Font(name="Times New Roman", size=12)
        center = Alignment(horizontal="center", vertical="center", wrap_text=True)
        left = Alignment(horizontal="left", vertical="center", wrap_text=True)

        def header(ws, cols, row=3):
            for i, (label, width) in enumerate(cols, start=1):
                c = ws.cell(row=row, column=i, value=label)
                c.font, c.fill, c.alignment, c.border = head_font, head_fill, center, border
                ws.column_dimensions[get_column_letter(i)].width = width
            ws.row_dimensions[row].height = 45
            ws.freeze_panes = ws.cell(row=row + 1, column=3)

        def put(ws, r, c, v, align=center):
            cell = ws.cell(row=r, column=c, value=v)
            if isinstance(v, str):
                cell.data_type = "s"
            cell.font, cell.alignment, cell.border = body, align, border

        wb = Workbook()
        ws = wb.active
        ws.title = f"Tổng hợp {p.year}"
        ws["A1"] = f"TỔNG HỢP ĐÁNH GIÁ, XẾP LOẠI CHẤT LƯỢNG VIÊN CHỨC NĂM {p.year} — VIỆN ĐỀ XUẤT"
        ws["A1"].font = Font(name="Times New Roman", size=14, bold=True)
        ws.merge_cells("A1:M1")
        ws["A1"].alignment = center
        header(ws, [("STT", 6), ("Họ và tên", 28), ("Phòng", 30), ("Trạng thái", 18),
                    ("Tự chấm", 10), ("Hội đồng", 10), ("Điểm cộng", 10), ("Hệ số", 8),
                    ("Tự xếp loại", 22), ("Gợi ý theo điểm", 22), ("Viện đề xuất", 22),
                    ("Người chốt", 10), ("Ghi chú", 24)])
        lab = ov["class_labels"]
        for n, r in enumerate(ov["rows"], start=1):
            vals = [n, r["full_name"], r.get("department_name"), r["status_label"],
                    _num(r.get("self_final")), _num(r.get("council_final")), _num(r.get("bonus")),
                    _num(r.get("coefficient")), lab.get(r.get("self_class") or "", ""),
                    lab.get(r.get("suggested_class") or "", "") if r.get("form_id") else "",
                    lab.get(r.get("unit_class") or "", ""),
                    "Đã chốt" if r.get("status") == "finalized" else "", ""]
            for c, v in enumerate(vals, start=1):
                put(ws, n + 3, c, v, left if c in (2, 3) else center)
        q_row = len(ov["rows"]) + 5
        for q in ov["quotas"]:
            ws.cell(row=q_row, column=2, value=(
                f"{q['template']['name']}: {q['excellent']} đề xuất Hoàn thành xuất sắc / "
                f"tối đa {q['allowed']} ({p.excellent_quota_pct}% của {q['good']} Hoàn thành tốt)"
                + ("" if q["ok"] else " — VƯỢT TỶ LỆ")
            )).font = Font(name="Times New Roman", size=12, italic=True,
                           color="000000" if q["ok"] else "C00000")
            q_row += 1

        # Sheet 2: mức Hội đồng chấm từng tiêu chí
        ws2 = wb.create_sheet("Chi tiết tiêu chí")
        forms = db.execute(select(EvalForm).where(EvalForm.period_id == p.id)).scalars().all()
        ws2["A1"] = f"ĐIỂM HỘI ĐỒNG CHẤM THEO TỪNG TIÊU CHÍ — NĂM {p.year}"
        ws2["A1"].font = Font(name="Times New Roman", size=14, bold=True)
        tpl_ids = list(dict.fromkeys(f.template_id for f in forms))
        row0 = 3
        for tid in tpl_ids:
            tree = svc.template_tree(db, tid)
            crits = [(c, lv) for _, cs in tree["groups"] for c, lv in cs]
            ws2.cell(row=row0 - 1, column=1, value=tree["template"].name).font = \
                Font(name="Times New Roman", size=12, bold=True)
            header(ws2, [("STT", 6), ("Họ và tên", 28)] + [(c.code, 7) for c, _ in crits]
                   + [("Ban đầu", 9), ("Cộng", 7), ("Hệ số", 7), ("Cuối", 9)], row=row0)
            for n, f in enumerate([f for f in forms if f.template_id == tid], start=1):
                r = svc.compute(db, f, tree)
                pts = {lv.id: lv.points for _, levels in crits for lv in levels}
                vals = [n, f.full_name]
                for c, _ in crits:
                    it = r["items"].get(c.id)
                    lv = (it.council_level_id or it.self_level_id) if it else None
                    vals.append(float(pts[lv]) if lv else None)
                cs = r["council"]
                vals += [float(cs.base), float(cs.bonus), float(f.coefficient), float(cs.final)]
                for col, v in enumerate(vals, start=1):
                    put(ws2, row0 + n, col, v, left if col == 2 else center)
            row0 += len(forms) + 4

        buf = io.BytesIO()
        wb.save(buf)
        audit_service.log_action(
            db, action="STAFF_EVAL_EXPORT", resource=svc.RESOURCE, user_id=user.id,
            resource_id=p.id, correlation_id=correlation_id, ip=ip, detail={"rows": len(ov["rows"])},
        )
        db.commit()
    return buf.getvalue(), f"danh-gia-vien-chuc-{p.year}-{date.today().isoformat()}.xlsx"


def _num(v):
    return None if v in (None, "") else float(v)
