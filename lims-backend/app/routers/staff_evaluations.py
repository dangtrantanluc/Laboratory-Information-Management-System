"""Router Đánh giá, xếp loại chất lượng viên chức (nội bộ Viện) — m55 — /staff-evaluations.

Mọi tài khoản tự đánh giá được phiếu của mình (staff_evaluation:self). Hội đồng chấm,
lãnh đạo chốt, Văn phòng quản lý kỳ — phạm vi chi tiết do service kiểm (thành viên Hội
đồng được gán theo từng kỳ, không theo vai trò).
"""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.concurrency import upload_slot
from app.core.deps import CurrentUser, get_current_user, require_permission
from app.core.error_codes import ErrorCode
from app.core.exceptions import AppException
from app.core.rate_limit import rate_limit
from app.core.request_meta import client_ip
from app.core.responses import ok
from app.db.database import get_db
from app.schemas.staff_evaluation import (
    AttachmentCreatedResponse,
    EvidenceListResponse,
    FormResponse,
    LockRequest,
    MaybeFormResponse,
    OverviewResponse,
    PeriodListResponse,
    PeriodRequest,
    PeriodResponse,
    ReasonRequest,
    SaveCouncilRequest,
    SaveSelfRequest,
    TemplateDetailResponse,
    TemplateListResponse,
)
from app.services import staff_eval_admin_service as admin
from app.services import staff_eval_service as svc

router = APIRouter(prefix="/staff-evaluations", tags=["staff-evaluations"])

_self = require_permission("staff_evaluation", "self")


def _cid(request: Request) -> Optional[str]:
    return getattr(request.state, "correlation_id", None)


def _meta(request: Request) -> dict:
    return {"correlation_id": _cid(request), "ip": client_ip(request)}


# ── Bộ tiêu chí ───────────────────────────────────────────────────
@router.get("/templates", response_model=TemplateListResponse)
def list_templates(user: CurrentUser = Depends(_self), db: Session = Depends(get_db)):
    return ok(admin.list_templates(db))


@router.get("/templates/{template_id}", response_model=TemplateDetailResponse)
def get_template(template_id: uuid.UUID, user: CurrentUser = Depends(_self),
                 db: Session = Depends(get_db)):
    return ok(admin.get_template(db, template_id))


# ── Kỳ đánh giá ───────────────────────────────────────────────────
@router.get("/periods", response_model=PeriodListResponse)
def list_periods(user: CurrentUser = Depends(_self), db: Session = Depends(get_db)):
    return ok(admin.list_periods(db, user=user))


@router.post("/periods", status_code=status.HTTP_201_CREATED, response_model=PeriodResponse)
def create_period(body: PeriodRequest, request: Request,
                  user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    if data.get("year") is None or data.get("template_id") is None:
        raise AppException(ErrorCode.VALIDATION_ERROR, "Cần năm và bộ tiêu chí", 422)
    return ok(admin.create_period(db, user=user, body=data, **_meta(request)))


@router.patch("/periods/{period_id}", response_model=PeriodResponse)
def update_period(period_id: uuid.UUID, body: PeriodRequest, request: Request,
                  user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    data.pop("year", None)
    return ok(admin.update_period(db, user=user, period_id=period_id, body=data, **_meta(request)))


@router.get("/periods/{period_id}/overview", response_model=OverviewResponse)
def overview(period_id: uuid.UUID, user: CurrentUser = Depends(get_current_user),
             db: Session = Depends(get_db)):
    return ok(admin.overview(db, user=user, period_id=period_id))


@router.post("/periods/{period_id}/lock", response_model=PeriodResponse)
def lock_period(period_id: uuid.UUID, request: Request, body: Optional[LockRequest] = None,
                user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(admin.lock_period(db, user=user, period_id=period_id, unlock=False,
                                allow_missing=bool(body and body.allow_missing), **_meta(request)))


@router.post("/periods/{period_id}/unlock", response_model=PeriodResponse)
def unlock_period(period_id: uuid.UUID, request: Request,
                  user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(admin.lock_period(db, user=user, period_id=period_id, unlock=True, **_meta(request)))


@router.get(
    "/periods/{period_id}/export.xlsx",
    response_class=Response,
    dependencies=[Depends(rate_limit("staff-eval-export", limit=20, window_seconds=60))],
)
def export_xlsx(period_id: uuid.UUID, request: Request,
                user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    content, filename = admin.export_xlsx(db, user=user, period_id=period_id, **_meta(request))
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/periods/{period_id}/my", response_model=MaybeFormResponse)
def get_my_form(period_id: uuid.UUID, user: CurrentUser = Depends(_self),
                db: Session = Depends(get_db)):
    return ok(svc.get_my_form(db, user=user, period_id=period_id))


@router.post("/periods/{period_id}/my", response_model=FormResponse)
def start_my_form(period_id: uuid.UUID, request: Request, user: CurrentUser = Depends(_self),
                  db: Session = Depends(get_db)):
    return ok(svc.start_my_form(db, user=user, period_id=period_id, **_meta(request)))


# ── Phiếu ─────────────────────────────────────────────────────────
@router.get("/forms/{form_id}", response_model=FormResponse)
def get_form(form_id: uuid.UUID, user: CurrentUser = Depends(get_current_user),
             db: Session = Depends(get_db)):
    return ok(svc.get_form(db, user=user, form_id=form_id))


@router.put("/forms/{form_id}/self", response_model=FormResponse)
def save_self(form_id: uuid.UUID, body: SaveSelfRequest, request: Request,
              user: CurrentUser = Depends(_self), db: Session = Depends(get_db)):
    return ok(svc.save_self(db, user=user, form_id=form_id,
                            body=body.model_dump(exclude_unset=True), **_meta(request)))


@router.post("/forms/{form_id}/submit", response_model=FormResponse)
def submit(form_id: uuid.UUID, request: Request, user: CurrentUser = Depends(_self),
           db: Session = Depends(get_db)):
    return ok(svc.submit(db, user=user, form_id=form_id, **_meta(request)))


@router.put("/forms/{form_id}/council", response_model=FormResponse)
def save_council(form_id: uuid.UUID, body: SaveCouncilRequest, request: Request,
                 user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(svc.save_council(db, user=user, form_id=form_id,
                               body=body.model_dump(exclude_unset=True), **_meta(request)))


@router.post("/forms/{form_id}/review", response_model=FormResponse)
def complete_review(form_id: uuid.UUID, request: Request,
                    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(svc.complete_review(db, user=user, form_id=form_id, **_meta(request)))


@router.post("/forms/{form_id}/return", response_model=FormResponse)
def return_form(form_id: uuid.UUID, body: ReasonRequest, request: Request,
                user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(svc.return_form(db, user=user, form_id=form_id, reason=body.reason, **_meta(request)))


@router.post("/forms/{form_id}/finalize", response_model=FormResponse)
def finalize(form_id: uuid.UUID, request: Request,
             user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(svc.finalize(db, user=user, form_id=form_id, undo=False, **_meta(request)))


@router.post("/forms/{form_id}/unfinalize", response_model=FormResponse)
def unfinalize(form_id: uuid.UUID, request: Request,
               user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(svc.finalize(db, user=user, form_id=form_id, undo=True, **_meta(request)))


# ── Minh chứng ────────────────────────────────────────────────────
@router.get("/forms/{form_id}/criteria/{criterion_id}/evidence", response_model=EvidenceListResponse)
def list_evidence(form_id: uuid.UUID, criterion_id: uuid.UUID,
                  user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(svc.list_evidence(db, user=user, form_id=form_id, criterion_id=criterion_id))


@router.post(
    "/forms/{form_id}/criteria/{criterion_id}/evidence",
    status_code=status.HTTP_201_CREATED, response_model=AttachmentCreatedResponse,
)
def upload_evidence(form_id: uuid.UUID, criterion_id: uuid.UUID, request: Request,
                    file: UploadFile = File(...), user: CurrentUser = Depends(_self),
                    db: Session = Depends(get_db)):
    with upload_slot():
        content = file.file.read()
        return ok(svc.upload_evidence(
            db, user=user, form_id=form_id, criterion_id=criterion_id,
            file_name=file.filename or "minh-chung", content=content, mime=file.content_type,
            **_meta(request),
        ))


@router.delete("/forms/{form_id}/evidence/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_evidence(form_id: uuid.UUID, attachment_id: uuid.UUID, request: Request,
                    user: CurrentUser = Depends(_self), db: Session = Depends(get_db)):
    svc.delete_evidence(db, user=user, form_id=form_id, attachment_id=attachment_id, **_meta(request))
