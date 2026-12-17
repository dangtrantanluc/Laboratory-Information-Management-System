"""Schemas Đánh giá, xếp loại chất lượng viên chức (nội bộ Viện) — m55.

Điểm truyền dạng CHUỖI thập phân ("13.5") — không float, tránh sai số khi cộng dồn.
"""
import uuid
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

Klass = Literal["excellent", "good", "pass", "fail"]
FormStatus = Literal["draft", "submitted", "returned", "reviewed", "finalized"]


# ── Requests ──────────────────────────────────────────────────────
class LevelChoice(BaseModel):
    criterion_id: uuid.UUID
    level_id: Optional[uuid.UUID] = None


class SelfBonusIn(BaseModel):
    description: str = Field(min_length=1, max_length=1000)
    self_points: float = Field(ge=0, le=100)


class Nd90In(BaseModel):
    political: Optional[str] = Field(default=None, max_length=5000)
    ethics: Optional[str] = Field(default=None, max_length=5000)
    manner: Optional[str] = Field(default=None, max_length=5000)
    discipline: Optional[str] = Field(default=None, max_length=5000)
    task_result: Optional[str] = Field(default=None, max_length=5000)
    service_attitude: Optional[str] = Field(default=None, max_length=5000)
    manager_unit_result: Optional[str] = Field(default=None, max_length=5000)
    manager_leadership: Optional[str] = Field(default=None, max_length=5000)
    manager_unity: Optional[str] = Field(default=None, max_length=5000)
    self_review: Optional[str] = Field(default=None, max_length=5000)


class SaveSelfRequest(BaseModel):
    items: list[LevelChoice] = Field(default_factory=list, max_length=200)
    bonus: Optional[list[SelfBonusIn]] = Field(default=None, max_length=50)
    staff_code: Optional[str] = Field(default=None, max_length=32)
    job_title: Optional[str] = Field(default=None, max_length=255)
    department_name: Optional[str] = Field(default=None, max_length=255)
    is_manager: Optional[bool] = None
    months_worked: Optional[int] = Field(default=None, ge=0, le=12)
    part_year_excused: Optional[bool] = None
    self_class: Optional[Klass] = None
    nd90: Optional[Nd90In] = None

    model_config = {"extra": "forbid"}


class CouncilBonusIn(BaseModel):
    id: Optional[uuid.UUID] = None
    description: Optional[str] = Field(default=None, max_length=1000)
    council_points: Optional[float] = Field(default=None, ge=0, le=100)


class SaveCouncilRequest(BaseModel):
    items: list[LevelChoice] = Field(default_factory=list, max_length=200)
    bonus: Optional[list[CouncilBonusIn]] = Field(default=None, max_length=50)
    coefficient: Optional[float] = Field(default=None, gt=0, le=1)
    coefficient_reason: Optional[str] = Field(default=None, max_length=2000)
    discipline: Optional[bool] = None
    discipline_note: Optional[str] = Field(default=None, max_length=2000)
    months_worked: Optional[int] = Field(default=None, ge=0, le=12)
    part_year_excused: Optional[bool] = None
    unit_class: Optional[Klass] = None
    unit_class_reason: Optional[str] = Field(default=None, max_length=2000)
    council_comment: Optional[str] = Field(default=None, max_length=5000)

    model_config = {"extra": "forbid"}


class LockRequest(BaseModel):
    allow_missing: bool = False

    model_config = {"extra": "forbid"}


class ReasonRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


class PeriodRequest(BaseModel):
    year: Optional[int] = Field(default=None, ge=2000, le=2100)
    title: Optional[str] = Field(default=None, max_length=255)
    template_id: Optional[uuid.UUID] = None
    self_deadline: Optional[date] = None
    council_deadline: Optional[date] = None
    excellent_quota_pct: Optional[int] = None
    council_user_ids: Optional[list[uuid.UUID]] = Field(default=None, max_length=50)

    model_config = {"extra": "forbid"}


# ── Responses ─────────────────────────────────────────────────────
class TemplateOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    job_groups: Optional[str]
    bonus_max: str
    source: Optional[str]


class LevelOut(BaseModel):
    id: uuid.UUID
    label: str
    points: str
    hint: Optional[str]


class CriterionOut(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    max_points: str
    hint: Optional[str]
    levels: list[LevelOut]


class FormCriterionOut(CriterionOut):
    item_id: Optional[uuid.UUID]
    self_level_id: Optional[uuid.UUID]
    council_level_id: Optional[uuid.UUID]
    evidence_count: int


class GroupOut(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    max_points: str
    criteria: list[CriterionOut]


class FormGroupOut(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    max_points: str
    self_points: str
    council_points: str
    criteria: list[FormCriterionOut]


class TemplateDetailOut(TemplateOut):
    groups: list[GroupOut]


class SideOut(BaseModel):
    groups: dict[str, str]
    base: str
    bonus: str
    total: str
    final: str
    complete: bool


class BonusOut(BaseModel):
    id: uuid.UUID
    description: str
    self_points: str
    council_points: Optional[str]


class PeriodBrief(BaseModel):
    id: uuid.UUID
    year: int
    title: str
    status: Literal["open", "locked"]
    self_deadline: Optional[date]
    council_deadline: Optional[date]


class Nd90Out(BaseModel):
    political: Optional[str] = None
    ethics: Optional[str] = None
    manner: Optional[str] = None
    discipline: Optional[str] = None
    task_result: Optional[str] = None
    service_attitude: Optional[str] = None
    manager_unit_result: Optional[str] = None
    manager_leadership: Optional[str] = None
    manager_unity: Optional[str] = None
    self_review: Optional[str] = None


class FormOut(BaseModel):
    id: uuid.UUID
    period: PeriodBrief
    template: TemplateOut
    status: FormStatus
    status_label: str
    user_id: uuid.UUID
    full_name: str
    staff_code: Optional[str]
    job_title: Optional[str]
    department_name: Optional[str]
    is_manager: bool
    months_worked: int
    part_year_excused: bool
    discipline: bool
    discipline_note: Optional[str]
    coefficient: str
    coefficient_reason: Optional[str]
    self_class: Optional[Klass]
    unit_class: Optional[Klass]
    unit_class_reason: Optional[str]
    nd90: Nd90Out
    council_comment: Optional[str]
    return_reason: Optional[str]
    submitted_at: Optional[datetime]
    reviewed_at: Optional[datetime]
    reviewed_by_name: Optional[str]
    finalized_at: Optional[datetime]
    finalized_by_name: Optional[str]
    groups: list[FormGroupOut]
    bonus: list[BonusOut]
    self: SideOut
    council: SideOut
    suggested_class: Optional[Klass]
    suggested_reason: str
    class_labels: dict[str, str]
    can_edit_self: bool
    can_review: bool
    can_return: bool
    can_finalize: bool


class UserRef(BaseModel):
    id: uuid.UUID
    full_name: str


class PeriodOut(BaseModel):
    id: uuid.UUID
    year: int
    title: str
    status: Literal["open", "locked"]
    template: TemplateOut
    self_deadline: Optional[date]
    council_deadline: Optional[date]
    excellent_quota_pct: int
    council: list[UserRef]
    locked_at: Optional[datetime]
    can_manage: bool
    can_view_all: bool
    can_finalize: bool


class OverviewRow(BaseModel):
    user_id: uuid.UUID
    full_name: str
    department_name: Optional[str]
    form_id: Optional[uuid.UUID]
    status: Optional[FormStatus]
    status_label: str
    self_final: Optional[str] = None
    council_final: Optional[str] = None
    bonus: Optional[str] = None
    coefficient: Optional[str] = None
    self_class: Optional[Klass] = None
    suggested_class: Optional[Klass] = None
    unit_class: Optional[Klass] = None


class QuotaOut(BaseModel):
    template: TemplateOut
    excellent: int
    good: int
    allowed: int
    ok: bool


class OverviewCounts(BaseModel):
    total: int
    missing: int
    not_finalized: int
    finalized: int


class OverviewOut(BaseModel):
    period: PeriodOut
    rows: list[OverviewRow]
    quotas: list[QuotaOut]
    class_labels: dict[str, str]
    counts: OverviewCounts
    can_lock: bool


class EvidenceOut(BaseModel):
    id: uuid.UUID
    file_name: str
    mime: Optional[str]
    size: int
    uploaded_at: datetime
    uploaded_by_name: Optional[str]


class AttachmentCreatedOut(BaseModel):
    id: uuid.UUID
    file_name: str
    mime: Optional[str]
    size: int
    uploaded_at: datetime


class FormResponse(BaseModel):
    success: bool
    data: FormOut


class MaybeFormResponse(BaseModel):
    success: bool
    data: Optional[FormOut]


class PeriodResponse(BaseModel):
    success: bool
    data: PeriodOut


class PeriodListResponse(BaseModel):
    success: bool
    data: list[PeriodOut]


class OverviewResponse(BaseModel):
    success: bool
    data: OverviewOut


class TemplateListResponse(BaseModel):
    success: bool
    data: list[TemplateOut]


class TemplateDetailResponse(BaseModel):
    success: bool
    data: TemplateDetailOut


class EvidenceListResponse(BaseModel):
    success: bool
    data: list[EvidenceOut]


class AttachmentCreatedResponse(BaseModel):
    success: bool
    data: AttachmentCreatedOut
