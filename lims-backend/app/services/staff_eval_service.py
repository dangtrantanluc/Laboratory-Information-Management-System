"""Service phiếu Đánh giá, xếp loại chất lượng viên chức (nội bộ Viện) — m55.

LUỒNG MỘT PHIẾU
    draft ──nộp──► submitted ──Hội đồng "Hoàn tất đánh giá, phân loại"──► reviewed
      ▲                 │ (trả lại, có lý do)                                 │
      └──── returned ◄──┘◄────────────────────────────────────────────────────┤
                                                       lãnh đạo chốt ──► finalized
- Viên chức chỉ sửa phần của mình khi phiếu ở draft / returned.
- Hội đồng (người có quyền review, hoặc có tên trong Hội đồng của kỳ) chấm cột Hội đồng
  khi phiếu đã nộp. Cột Hội đồng để trống ở tiêu chí nào thì coi như ĐỒNG Ý mức tự chấm.
  Không ai chấm cột Hội đồng cho chính phiếu của mình.
- Kỳ đã khoá thì mọi phiếu chỉ còn xem.

Quy tắc tính: staff_eval_scoring. Quản lý kỳ, tổng hợp, xuất Excel: staff_eval_admin_service.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser
from app.core.error_codes import ErrorCode
from app.core.exceptions import AppException, conflict, forbidden, not_found
from app.core.rbac import find_permission
from app.models.attachment import Attachment
from app.models.department import Department
from app.models.hr import HrProfile
from app.models.staff_evaluation import (
    CLASS_LABELS, CLASSES, COUNCIL_EDITABLE, FORM_STATUS_LABELS, ND90_FIELDS, SELF_EDITABLE,
    EvalBonusItem, EvalForm, EvalFormItem, EvalPeriod, EvalPeriodCouncil, EvalTemplate,
    EvalTemplateCriterion, EvalTemplateGroup, EvalTemplateLevel,
)
from app.models.user import User
from app.services import audit_service, notification_service
from app.services import staff_eval_scoring as sc

RESOURCE = "staff_evaluation"
OWNER_TYPE = "eval_item"


# ── Quyền ─────────────────────────────────────────────────────────
def _has(db: Session, user: CurrentUser, action: str) -> bool:
    return find_permission(db, user.role, RESOURCE, action) is not None


def can_manage(db: Session, user: CurrentUser) -> bool:
    return _has(db, user, "manage")


def can_finalize(db: Session, user: CurrentUser) -> bool:
    return _has(db, user, "finalize")


def is_reviewer(db: Session, user: CurrentUser, period_id: uuid.UUID) -> bool:
    if _has(db, user, "review"):
        return True
    return db.execute(
        select(EvalPeriodCouncil).where(
            EvalPeriodCouncil.period_id == period_id, EvalPeriodCouncil.user_id == user.id,
        )
    ).first() is not None


def can_view_all(db: Session, user: CurrentUser, period_id: uuid.UUID) -> bool:
    return can_manage(db, user) or can_finalize(db, user) or is_reviewer(db, user, period_id)


def _invalid(msg: str) -> AppException:
    return AppException(ErrorCode.VALIDATION_ERROR, msg, 422)


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ── Bộ tiêu chí ───────────────────────────────────────────────────
def template_tree(db: Session, template_id: uuid.UUID) -> dict:
    t = db.get(EvalTemplate, template_id)
    if t is None:
        raise not_found("Không tìm thấy bộ tiêu chí")
    groups = db.execute(
        select(EvalTemplateGroup).where(EvalTemplateGroup.template_id == t.id)
        .order_by(EvalTemplateGroup.sort_order)
    ).scalars().all()
    crits = db.execute(
        select(EvalTemplateCriterion).where(
            EvalTemplateCriterion.group_id.in_([g.id for g in groups] or [None])
        ).order_by(EvalTemplateCriterion.sort_order)
    ).scalars().all()
    levels = db.execute(
        select(EvalTemplateLevel).where(
            EvalTemplateLevel.criterion_id.in_([c.id for c in crits] or [None])
        ).order_by(EvalTemplateLevel.sort_order)
    ).scalars().all()
    lv_by_c: dict = {}
    for lv in levels:
        lv_by_c.setdefault(lv.criterion_id, []).append(lv)
    c_by_g: dict = {}
    for c in crits:
        c_by_g.setdefault(c.group_id, []).append(c)
    return {
        "template": t,
        "groups": [(g, [(c, lv_by_c.get(c.id, [])) for c in c_by_g.get(g.id, [])]) for g in groups],
    }


def _template_out(t: EvalTemplate) -> dict:
    return {
        "id": t.id, "code": t.code, "name": t.name, "job_groups": t.job_groups,
        "bonus_max": str(t.bonus_max), "source": t.source,
    }


# ── Tính điểm một phiếu ───────────────────────────────────────────
def compute(db: Session, form: EvalForm, tree: Optional[dict] = None) -> dict:
    tree = tree or template_tree(db, form.template_id)
    items = {
        i.criterion_id: i for i in db.execute(
            select(EvalFormItem).where(EvalFormItem.form_id == form.id)
        ).scalars()
    }
    bonus = db.execute(
        select(EvalBonusItem).where(EvalBonusItem.form_id == form.id)
        .order_by(EvalBonusItem.sort_order)
    ).scalars().all()
    points = {}
    self_groups, council_groups = {}, {}
    self_complete = council_complete = True
    for g, crits in tree["groups"]:
        s_sum = c_sum = Decimal("0")
        for c, levels in crits:
            pts = {lv.id: lv.points for lv in levels}
            points.update(pts)
            it = items.get(c.id)
            s_lv = it.self_level_id if it else None
            c_lv = (it.council_level_id or s_lv) if it else None
            if s_lv is None:
                self_complete = False
            else:
                s_sum += pts[s_lv]
            if c_lv is None:
                council_complete = False
            else:
                c_sum += pts[c_lv]
        self_groups[g.code] = s_sum
        council_groups[g.code] = c_sum
    bonus_max = tree["template"].bonus_max
    s_bonus = sum((b.self_points for b in bonus), Decimal("0"))
    c_bonus = sum((b.council_points if b.council_points is not None else b.self_points
                   for b in bonus), Decimal("0"))
    self_side = sc.side_score(self_groups, bonus_raw=s_bonus, bonus_max=bonus_max,
                              coefficient=form.coefficient, complete=self_complete)
    council_side = sc.side_score(council_groups, bonus_raw=c_bonus, bonus_max=bonus_max,
                                 coefficient=form.coefficient, complete=council_complete)
    suggested, reason = sc.suggest_class(
        council_side.final, discipline=form.discipline, months_worked=form.months_worked,
        part_year_excused=form.part_year_excused,
    )
    return {
        "items": items, "bonus": bonus, "self": self_side, "council": council_side,
        "suggested": suggested, "suggested_reason": reason, "bonus_raw_self": s_bonus,
    }


def _side_out(s: sc.SideScore) -> dict:
    return {
        "groups": {k: sc.fmt(v) for k, v in s.groups.items()}, "base": sc.fmt(s.base),
        "bonus": sc.fmt(s.bonus), "total": sc.fmt(s.total), "final": sc.fmt(s.final),
        "complete": s.complete,
    }


# ── Đọc phiếu ─────────────────────────────────────────────────────
def _get_form(db: Session, form_id: uuid.UUID, *, lock: bool = False) -> EvalForm:
    q = select(EvalForm).where(EvalForm.id == form_id)
    if lock:
        q = q.with_for_update()
    f = db.execute(q).scalar_one_or_none()
    if f is None:
        raise not_found("Không tìm thấy phiếu đánh giá")
    return f


def assert_can_view(db: Session, user: CurrentUser, form: EvalForm) -> None:
    if form.user_id != user.id and not can_view_all(db, user, form.period_id):
        raise forbidden("Bạn không xem được phiếu đánh giá của người khác")


def _names(db: Session, ids) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return dict(db.execute(select(User.id, User.full_name).where(User.id.in_(ids))).all())


def serialize(db: Session, user: CurrentUser, form: EvalForm) -> dict:
    period = db.get(EvalPeriod, form.period_id)
    tree = template_tree(db, form.template_id)
    r = compute(db, form, tree)
    items = r["items"]
    item_ids = [i.id for i in items.values()]
    ev_counts = dict(db.execute(
        select(Attachment.owner_id, func.count()).where(
            Attachment.owner_type == OWNER_TYPE, Attachment.owner_id.in_(item_ids or [None]),
            Attachment.deleted_at.is_(None),
        ).group_by(Attachment.owner_id)
    ).all())
    groups = []
    for g, crits in tree["groups"]:
        groups.append({
            "id": g.id, "code": g.code, "title": g.title, "max_points": str(g.max_points),
            "self_points": sc.fmt(r["self"].groups[g.code]),
            "council_points": sc.fmt(r["council"].groups[g.code]),
            "criteria": [{
                "id": c.id, "code": c.code, "title": c.title, "max_points": str(c.max_points),
                "hint": c.hint,
                "levels": [{"id": lv.id, "label": lv.label, "points": str(lv.points),
                            "hint": lv.hint} for lv in levels],
                "item_id": items[c.id].id if c.id in items else None,
                "self_level_id": items[c.id].self_level_id if c.id in items else None,
                "council_level_id": items[c.id].council_level_id if c.id in items else None,
                "evidence_count": ev_counts.get(items[c.id].id, 0) if c.id in items else 0,
            } for c, levels in crits],
        })
    names = _names(db, [form.reviewed_by, form.finalized_by])
    locked = period.status == "locked"
    owner = form.user_id == user.id
    reviewer = is_reviewer(db, user, form.period_id) and not owner
    return {
        "id": form.id,
        "period": {
            "id": period.id, "year": period.year, "title": period.title, "status": period.status,
            "self_deadline": period.self_deadline, "council_deadline": period.council_deadline,
        },
        "template": _template_out(tree["template"]),
        "status": form.status,
        "status_label": FORM_STATUS_LABELS[form.status],
        "user_id": form.user_id,
        "full_name": form.full_name,
        "staff_code": form.staff_code,
        "job_title": form.job_title,
        "department_name": form.department_name,
        "is_manager": form.is_manager,
        "months_worked": form.months_worked,
        "part_year_excused": form.part_year_excused,
        "discipline": form.discipline,
        "discipline_note": form.discipline_note,
        "coefficient": str(form.coefficient),
        "coefficient_reason": form.coefficient_reason,
        "self_class": form.self_class,
        "unit_class": form.unit_class,
        "unit_class_reason": form.unit_class_reason,
        "nd90": {k: (form.nd90 or {}).get(k) for k in ND90_FIELDS},
        "council_comment": form.council_comment,
        "return_reason": form.return_reason,
        "submitted_at": form.submitted_at,
        "reviewed_at": form.reviewed_at,
        "reviewed_by_name": names.get(form.reviewed_by),
        "finalized_at": form.finalized_at,
        "finalized_by_name": names.get(form.finalized_by),
        "groups": groups,
        "bonus": [{"id": b.id, "description": b.description, "self_points": str(b.self_points),
                   "council_points": None if b.council_points is None else str(b.council_points)}
                  for b in r["bonus"]],
        "self": _side_out(r["self"]),
        "council": _side_out(r["council"]),
        "suggested_class": r["suggested"],
        "suggested_reason": r["suggested_reason"],
        "class_labels": CLASS_LABELS,
        "can_edit_self": owner and not locked and form.status in SELF_EDITABLE,
        "can_review": reviewer and not locked and form.status in COUNCIL_EDITABLE,
        "can_return": reviewer and not locked and form.status in COUNCIL_EDITABLE,
        "can_finalize": can_finalize(db, user) and not locked
        and form.status in ("reviewed", "finalized"),
    }


def get_form(db: Session, *, user: CurrentUser, form_id: uuid.UUID) -> dict:
    f = _get_form(db, form_id)
    assert_can_view(db, user, f)
    return serialize(db, user, f)


def _get_period(db: Session, period_id: uuid.UUID) -> EvalPeriod:
    p = db.get(EvalPeriod, period_id)
    if p is None:
        raise not_found("Không tìm thấy kỳ đánh giá")
    return p


def get_my_form(db: Session, *, user: CurrentUser, period_id: uuid.UUID) -> Optional[dict]:
    if not _has(db, user, "self"):
        raise forbidden()
    _get_period(db, period_id)
    f = db.execute(
        select(EvalForm).where(EvalForm.period_id == period_id, EvalForm.user_id == user.id)
    ).scalar_one_or_none()
    return serialize(db, user, f) if f else None


def start_my_form(
    db: Session, *, user: CurrentUser, period_id: uuid.UUID,
    correlation_id: Optional[str], ip: Optional[str],
) -> dict:
    """Lập phiếu của chính mình (gọi lại vẫn chỉ một phiếu)."""
    if not _has(db, user, "self"):
        raise forbidden()
    p = _get_period(db, period_id)
    existing = db.execute(
        select(EvalForm).where(EvalForm.period_id == p.id, EvalForm.user_id == user.id)
    ).scalar_one_or_none()
    if existing:
        return serialize(db, user, existing)
    if p.status == "locked":
        raise conflict(ErrorCode.INVALID_STATE, "Kỳ đánh giá đã khoá")
    u = db.get(User, user.id)
    hr = db.execute(select(HrProfile).where(HrProfile.user_id == user.id)).scalar_one_or_none()
    dept = db.get(Department, u.department_id) if u.department_id else None
    f = EvalForm(
        period_id=p.id, user_id=user.id, template_id=p.template_id,
        full_name=(hr.full_name if hr else None) or u.full_name,
        job_title=(hr.job_title if hr else None),
        department_name=dept.name if dept else None,
        is_manager=user.role in ("leader", "lab_manager"),
    )
    db.add(f)
    db.flush()
    audit_service.log_action(
        db, action="STAFF_EVAL_CREATE", resource=RESOURCE, user_id=user.id, resource_id=f.id,
        correlation_id=correlation_id, ip=ip, detail={"year": p.year},
    )
    db.commit()
    db.refresh(f)
    return serialize(db, user, f)


# ── Ghi ───────────────────────────────────────────────────────────
def _assert_period_open(db: Session, form: EvalForm) -> None:
    if db.get(EvalPeriod, form.period_id).status == "locked":
        raise conflict(ErrorCode.INVALID_STATE, "Kỳ đánh giá đã khoá — chỉ còn xem")


def _valid_levels(tree: dict) -> dict:
    """level_id → criterion_id của bộ tiêu chí."""
    return {lv.id: c.id for _, crits in tree["groups"] for c, levels in crits for lv in levels}


def _criteria_ids(tree: dict) -> set:
    return {c.id for _, crits in tree["groups"] for c, _ in crits}


def _upsert_levels(db: Session, form: EvalForm, tree: dict, choices: list, field: str) -> None:
    valid = _valid_levels(tree)
    crit_ids = _criteria_ids(tree)
    items = {
        i.criterion_id: i for i in db.execute(
            select(EvalFormItem).where(EvalFormItem.form_id == form.id)
        ).scalars()
    }
    for ch in choices:
        cid, lid = ch["criterion_id"], ch.get("level_id")
        if cid not in crit_ids:
            raise _invalid("Tiêu chí không thuộc bộ tiêu chí của phiếu")
        if lid is not None and valid.get(lid) != cid:
            raise _invalid("Mức điểm không thuộc tiêu chí đã chọn")
        it = items.get(cid)
        if it is None:
            it = EvalFormItem(form_id=form.id, criterion_id=cid)
            db.add(it)
            items[cid] = it
        setattr(it, field, lid)
    db.flush()


def _clean(s: Optional[str]) -> Optional[str]:
    s = (s or "").strip()
    return s or None


def save_self(
    db: Session, *, user: CurrentUser, form_id: uuid.UUID, body: dict,
    correlation_id: Optional[str], ip: Optional[str],
) -> dict:
    f = _get_form(db, form_id, lock=True)
    if f.user_id != user.id:
        raise forbidden("Chỉ người được đánh giá mới tự chấm phiếu này")
    _assert_period_open(db, f)
    if f.status not in SELF_EDITABLE:
        raise conflict(ErrorCode.INVALID_STATE, "Phiếu đã nộp — không sửa được phần tự chấm")
    tree = template_tree(db, f.template_id)
    _upsert_levels(db, f, tree, body.get("items") or [], "self_level_id")

    bonus = body.get("bonus")
    if bonus is not None:
        total = sum((sc.d(b["self_points"]) for b in bonus), Decimal("0"))
        if total > tree["template"].bonus_max:
            raise _invalid(f"Tổng điểm cộng tối đa {tree['template'].bonus_max}")
        db.query(EvalBonusItem).filter(EvalBonusItem.form_id == f.id).delete()
        for i, b in enumerate(bonus):
            desc = _clean(b.get("description"))
            if not desc:
                raise _invalid("Ghi rõ nội dung từng khoản điểm cộng")
            db.add(EvalBonusItem(form_id=f.id, description=desc,
                                 self_points=sc.d(b["self_points"]), sort_order=i))
    for k in ("staff_code", "job_title", "department_name"):
        if k in body:
            setattr(f, k, _clean(body[k]))
    for k in ("is_manager", "part_year_excused"):
        if k in body and body[k] is not None:
            setattr(f, k, bool(body[k]))
    if body.get("months_worked") is not None:
        f.months_worked = int(body["months_worked"])
    if "self_class" in body:
        if body["self_class"] not in (None, *CLASSES):
            raise _invalid("Mức tự xếp loại không hợp lệ")
        f.self_class = body["self_class"]
    if body.get("nd90") is not None:
        nd = dict(f.nd90 or {})
        for k in ND90_FIELDS:
            if k in body["nd90"]:
                nd[k] = _clean(body["nd90"][k])
        f.nd90 = nd
    f.updated_at = _now()
    audit_service.log_action(
        db, action="STAFF_EVAL_SELF_SAVE", resource=RESOURCE, user_id=user.id, resource_id=f.id,
        correlation_id=correlation_id, ip=ip, detail={"items": len(body.get("items") or [])},
    )
    db.commit()
    db.refresh(f)
    return serialize(db, user, f)


def _council_user_ids(db: Session, period_id: uuid.UUID) -> list:
    ids = set(db.execute(
        select(EvalPeriodCouncil.user_id).where(EvalPeriodCouncil.period_id == period_id)
    ).scalars())
    ids |= set(db.execute(
        select(User.id).where(User.role == "leader", User.status == "active")
    ).scalars())
    return list(ids)


def _notify(db: Session, user_ids, *, type_: str, title: str, body: Optional[str], form: EvalForm):
    for uid in set(user_ids):
        notification_service.create_notification(
            db, user_id=uid, type=type_, title=title, body=body,
            ref_type="staff_evaluation", ref_id=form.id,
        )


def submit(
    db: Session, *, user: CurrentUser, form_id: uuid.UUID,
    correlation_id: Optional[str], ip: Optional[str],
) -> dict:
    f = _get_form(db, form_id, lock=True)
    if f.user_id != user.id:
        raise forbidden()
    _assert_period_open(db, f)
    if f.status not in SELF_EDITABLE:
        raise conflict(ErrorCode.INVALID_STATE_TRANSITION, "Phiếu đã nộp")
    r = compute(db, f)
    if not r["self"].complete:
        raise _invalid("Chưa chọn mức cho đủ các tiêu chí")
    if f.self_class is None:
        raise _invalid("Chọn mức tự xếp loại chất lượng (phiếu ĐGPL, mục II.2)")
    f.status = "submitted"
    f.submitted_at = _now()
    f.updated_at = _now()
    audit_service.log_action(
        db, action="STAFF_EVAL_SUBMIT", resource=RESOURCE, user_id=user.id, resource_id=f.id,
        correlation_id=correlation_id, ip=ip, detail={"self_final": str(r["self"].final)},
    )
    _notify(db, [u for u in _council_user_ids(db, f.period_id) if u != user.id],
            type_="staff_eval_submitted", form=f,
            title=f"{f.full_name} đã nộp phiếu tự đánh giá", body=f"Tự chấm {r['self'].final} điểm")
    db.commit()
    db.refresh(f)
    return serialize(db, user, f)


def _assert_reviewer(db: Session, user: CurrentUser, f: EvalForm) -> None:
    if f.user_id == user.id:
        raise forbidden("Không chấm cột Hội đồng cho chính phiếu của mình")
    if not is_reviewer(db, user, f.period_id):
        raise forbidden("Chỉ thành viên Hội đồng đánh giá mới chấm được")


def save_council(
    db: Session, *, user: CurrentUser, form_id: uuid.UUID, body: dict,
    correlation_id: Optional[str], ip: Optional[str],
) -> dict:
    f = _get_form(db, form_id, lock=True)
    _assert_reviewer(db, user, f)
    _assert_period_open(db, f)
    if f.status not in COUNCIL_EDITABLE:
        raise conflict(ErrorCode.INVALID_STATE, "Phiếu chưa nộp hoặc đã chốt")
    tree = template_tree(db, f.template_id)
    _upsert_levels(db, f, tree, body.get("items") or [], "council_level_id")

    if body.get("bonus") is not None:
        existing = {b.id: b for b in db.execute(
            select(EvalBonusItem).where(EvalBonusItem.form_id == f.id)
        ).scalars()}
        for i, b in enumerate(body["bonus"]):
            pts = None if b.get("council_points") is None else sc.d(b["council_points"])
            if b.get("id"):
                row = existing.get(b["id"])
                if row is None:
                    raise _invalid("Khoản điểm cộng không thuộc phiếu này")
                row.council_points = pts
            else:  # Hội đồng bổ sung khoản cộng viên chức chưa kê
                desc = _clean(b.get("description"))
                if not desc:
                    raise _invalid("Ghi rõ nội dung khoản điểm cộng")
                db.add(EvalBonusItem(form_id=f.id, description=desc, self_points=0,
                                     council_points=pts or 0, sort_order=100 + i))
        db.flush()
        c_total = sum((
            (b.council_points if b.council_points is not None else b.self_points)
            for b in db.execute(select(EvalBonusItem).where(EvalBonusItem.form_id == f.id)).scalars()
        ), Decimal("0"))
        if c_total > tree["template"].bonus_max:
            raise _invalid(f"Tổng điểm cộng tối đa {tree['template'].bonus_max}")

    if body.get("coefficient") is not None:
        coef = sc.d(body["coefficient"])
        if not (Decimal("0") < coef <= Decimal("1")):
            raise _invalid("Hệ số điều chỉnh phải trong khoảng (0; 1]")
        reason = _clean(body.get("coefficient_reason"))
        if coef != Decimal("1") and not reason:
            raise _invalid("Hệ số khác 1 phải ghi rõ lý do")
        f.coefficient = coef
        f.coefficient_reason = reason if coef != Decimal("1") else None
    if body.get("discipline") is not None:
        f.discipline = bool(body["discipline"])
        f.discipline_note = _clean(body.get("discipline_note")) if f.discipline else None
        if f.discipline and not f.discipline_note:
            raise _invalid("Ghi rõ hình thức kỷ luật / kết luận vi phạm")
    for k in ("months_worked",):
        if body.get(k) is not None:
            f.months_worked = int(body[k])
    if body.get("part_year_excused") is not None:
        f.part_year_excused = bool(body["part_year_excused"])
    if "unit_class" in body:
        if body["unit_class"] not in (None, *CLASSES):
            raise _invalid("Mức đề xuất không hợp lệ")
        f.unit_class = body["unit_class"]
    if "unit_class_reason" in body:
        f.unit_class_reason = _clean(body["unit_class_reason"])
    if "council_comment" in body:
        f.council_comment = _clean(body["council_comment"])
    db.flush()
    r = compute(db, f, tree)
    err = sc.unit_class_error(f.unit_class, r["suggested"])
    if err:
        raise _invalid(err)
    f.updated_at = _now()
    audit_service.log_action(
        db, action="STAFF_EVAL_COUNCIL_SAVE", resource=RESOURCE, user_id=user.id,
        resource_id=f.id, correlation_id=correlation_id, ip=ip,
        detail={"council_final": str(r["council"].final), "unit_class": f.unit_class},
    )
    db.commit()
    db.refresh(f)
    return serialize(db, user, f)


def complete_review(
    db: Session, *, user: CurrentUser, form_id: uuid.UUID,
    correlation_id: Optional[str], ip: Optional[str],
) -> dict:
    """Nút "Hoàn tất đánh giá, phân loại" của Hội đồng."""
    f = _get_form(db, form_id, lock=True)
    _assert_reviewer(db, user, f)
    _assert_period_open(db, f)
    if f.status != "submitted":
        raise conflict(ErrorCode.INVALID_STATE_TRANSITION, "Phiếu không ở trạng thái chờ Hội đồng")
    r = compute(db, f)
    if r["suggested"] is not None and f.unit_class is None:
        raise _invalid("Chọn mức Viện đề xuất xếp loại (phiếu ĐGPL, mục IV)")
    if f.unit_class and r["suggested"] and sc.CLASS_ORDER[f.unit_class] < sc.CLASS_ORDER[r["suggested"]] \
            and not f.unit_class_reason:
        raise _invalid("Đề xuất thấp hơn mức gợi ý theo điểm — ghi rõ lý do")
    f.status = "reviewed"
    f.reviewed_by = user.id
    f.reviewed_at = _now()
    f.updated_at = _now()
    audit_service.log_action(
        db, action="STAFF_EVAL_REVIEW", resource=RESOURCE, user_id=user.id, resource_id=f.id,
        correlation_id=correlation_id, ip=ip,
        detail={"council_final": str(r["council"].final), "unit_class": f.unit_class},
    )
    db.commit()
    db.refresh(f)
    return serialize(db, user, f)


def return_form(
    db: Session, *, user: CurrentUser, form_id: uuid.UUID, reason: str,
    correlation_id: Optional[str], ip: Optional[str],
) -> dict:
    f = _get_form(db, form_id, lock=True)
    _assert_reviewer(db, user, f)
    _assert_period_open(db, f)
    if f.status not in COUNCIL_EDITABLE:
        raise conflict(ErrorCode.INVALID_STATE_TRANSITION, "Chỉ trả lại phiếu đã nộp")
    f.status = "returned"
    f.return_reason = reason.strip()
    f.updated_at = _now()
    audit_service.log_action(
        db, action="STAFF_EVAL_RETURN", resource=RESOURCE, user_id=user.id, resource_id=f.id,
        correlation_id=correlation_id, ip=ip, detail={"reason": f.return_reason},
    )
    _notify(db, [f.user_id], type_="staff_eval_returned", form=f,
            title="Phiếu tự đánh giá bị Hội đồng trả lại", body=f.return_reason)
    db.commit()
    db.refresh(f)
    return serialize(db, user, f)


def finalize(
    db: Session, *, user: CurrentUser, form_id: uuid.UUID, undo: bool,
    correlation_id: Optional[str], ip: Optional[str],
) -> dict:
    f = _get_form(db, form_id, lock=True)
    if not can_finalize(db, user):
        raise forbidden("Chỉ lãnh đạo Viện chốt kết quả")
    _assert_period_open(db, f)
    if undo:
        if f.status != "finalized":
            raise conflict(ErrorCode.INVALID_STATE_TRANSITION, "Phiếu chưa chốt")
        f.status, f.finalized_by, f.finalized_at = "reviewed", None, None
    else:
        if f.status != "reviewed":
            raise conflict(ErrorCode.INVALID_STATE_TRANSITION, "Hội đồng chưa hoàn tất đánh giá")
        f.status, f.finalized_by, f.finalized_at = "finalized", user.id, _now()
    f.updated_at = _now()
    audit_service.log_action(
        db, action="STAFF_EVAL_UNFINALIZE" if undo else "STAFF_EVAL_FINALIZE", resource=RESOURCE,
        user_id=user.id, resource_id=f.id, correlation_id=correlation_id, ip=ip,
        detail={"unit_class": f.unit_class},
    )
    if not undo:
        _notify(db, [f.user_id], type_="staff_eval_finalized", form=f,
                title=f"Viện đã chốt kết quả đánh giá năm {db.get(EvalPeriod, f.period_id).year}",
                body=CLASS_LABELS.get(f.unit_class or "", None))
    db.commit()
    db.refresh(f)
    return serialize(db, user, f)


# ── Minh chứng theo tiêu chí ──────────────────────────────────────
def _item_for(db: Session, f: EvalForm, criterion_id: uuid.UUID, *, create: bool) -> Optional[EvalFormItem]:
    if criterion_id not in _criteria_ids(template_tree(db, f.template_id)):
        raise not_found("Tiêu chí không thuộc phiếu này")
    it = db.execute(
        select(EvalFormItem).where(EvalFormItem.form_id == f.id,
                                   EvalFormItem.criterion_id == criterion_id)
    ).scalar_one_or_none()
    if it is None and create:
        it = EvalFormItem(form_id=f.id, criterion_id=criterion_id)
        db.add(it)
        db.flush()
    return it


def list_evidence(db: Session, *, user: CurrentUser, form_id: uuid.UUID, criterion_id: uuid.UUID) -> list:
    f = _get_form(db, form_id)
    assert_can_view(db, user, f)
    it = _item_for(db, f, criterion_id, create=False)
    if it is None:
        return []
    rows = db.execute(
        select(Attachment).where(Attachment.owner_type == OWNER_TYPE, Attachment.owner_id == it.id,
                                 Attachment.deleted_at.is_(None))
        .order_by(Attachment.uploaded_at)
    ).scalars().all()
    names = _names(db, [a.uploaded_by for a in rows])
    return [{"id": a.id, "file_name": a.file_name, "mime": a.mime, "size": a.size,
             "uploaded_at": a.uploaded_at, "uploaded_by_name": names.get(a.uploaded_by)}
            for a in rows]


def _assert_can_edit_evidence(db: Session, user: CurrentUser, f: EvalForm) -> None:
    if f.user_id != user.id:
        raise forbidden("Chỉ người được đánh giá mới gắn minh chứng")
    _assert_period_open(db, f)
    if f.status not in SELF_EDITABLE:
        raise conflict(ErrorCode.INVALID_STATE, "Phiếu đã nộp — không sửa minh chứng")


def upload_evidence(
    db: Session, *, user: CurrentUser, form_id: uuid.UUID, criterion_id: uuid.UUID,
    file_name: str, content: bytes, mime: Optional[str],
    correlation_id: Optional[str], ip: Optional[str],
) -> dict:
    from app.services import attachment_service

    f = _get_form(db, form_id)
    _assert_can_edit_evidence(db, user, f)
    it = _item_for(db, f, criterion_id, create=True)
    db.commit()
    return attachment_service.create_attachment(
        db, user=user, owner_type=OWNER_TYPE, owner_id=it.id, file_name=file_name,
        content=content, mime=mime, correlation_id=correlation_id, ip=ip, skip_authz=True,
    )


def delete_evidence(
    db: Session, *, user: CurrentUser, form_id: uuid.UUID, attachment_id: uuid.UUID,
    correlation_id: Optional[str], ip: Optional[str],
) -> None:
    f = _get_form(db, form_id)
    _assert_can_edit_evidence(db, user, f)
    a = db.get(Attachment, attachment_id)
    item_ids = set(db.execute(
        select(EvalFormItem.id).where(EvalFormItem.form_id == f.id)
    ).scalars())
    if a is None or a.deleted_at is not None or a.owner_type != OWNER_TYPE or a.owner_id not in item_ids:
        raise not_found("Không tìm thấy minh chứng")
    a.deleted_at = _now()
    audit_service.log_action(
        db, action="ATTACHMENT_DELETE", resource=OWNER_TYPE, user_id=user.id, resource_id=a.owner_id,
        correlation_id=correlation_id, ip=ip, detail={"attachment_id": str(a.id)},
    )
    db.commit()


# Dùng cho attachment_authz (đường tải tệp chung GET /attachments/{id}).
def authz_read_item(db: Session, user: CurrentUser, item_id: uuid.UUID) -> None:
    it = db.get(EvalFormItem, item_id)
    if it is None:
        raise not_found("Không tìm thấy minh chứng")
    assert_can_view(db, user, _get_form(db, it.form_id))


def authz_write_item(db: Session, user: CurrentUser, item_id: uuid.UUID) -> None:
    it = db.get(EvalFormItem, item_id)
    if it is None:
        raise not_found("Không tìm thấy minh chứng")
    _assert_can_edit_evidence(db, user, _get_form(db, it.form_id))
