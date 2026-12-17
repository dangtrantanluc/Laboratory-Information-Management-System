/**
 * Đánh giá, xếp loại chất lượng viên chức (nội bộ Viện) — m55.
 * Kiểu dữ liệu để ngay tại đây (types/index.ts đã vượt trần kích thước).
 * Điểm là CHUỖI thập phân ("13.5") — không parseFloat để cộng; xem lib tính ở dưới.
 */
import { apiDelete, apiDownload, apiGet, apiPatch, apiPost, apiPut, apiUpload, saveBlob } from '@/lib/api';

export type EvalClass = 'excellent' | 'good' | 'pass' | 'fail';
export type FormStatus = 'draft' | 'submitted' | 'returned' | 'reviewed' | 'finalized';

export const CLASS_LABELS: Record<EvalClass, string> = {
  excellent: 'Hoàn thành xuất sắc nhiệm vụ',
  good: 'Hoàn thành tốt nhiệm vụ',
  pass: 'Hoàn thành nhiệm vụ',
  fail: 'Không hoàn thành nhiệm vụ',
};
export const CLASS_ORDER: Record<EvalClass, number> = { fail: 0, pass: 1, good: 2, excellent: 3 };

export interface EvalTemplate {
  id: string;
  code: string;
  name: string;
  job_groups: string | null;
  bonus_max: string;
  source: string | null;
}
export interface EvalLevel {
  id: string;
  label: string;
  points: string;
  hint: string | null;
}
export interface EvalCriterion {
  id: string;
  code: string;
  title: string;
  max_points: string;
  hint: string | null;
  levels: EvalLevel[];
  item_id: string | null;
  self_level_id: string | null;
  council_level_id: string | null;
  evidence_count: number;
}
export interface EvalGroup {
  id: string;
  code: string;
  title: string;
  max_points: string;
  self_points: string;
  council_points: string;
  criteria: EvalCriterion[];
}
export interface EvalSide {
  groups: Record<string, string>;
  base: string;
  bonus: string;
  total: string;
  final: string;
  complete: boolean;
}
export interface EvalBonus {
  id: string;
  description: string;
  self_points: string;
  council_points: string | null;
}
export type Nd90Key =
  | 'political'
  | 'ethics'
  | 'manner'
  | 'discipline'
  | 'task_result'
  | 'service_attitude'
  | 'manager_unit_result'
  | 'manager_leadership'
  | 'manager_unity'
  | 'self_review';

export interface EvalForm {
  id: string;
  period: {
    id: string;
    year: number;
    title: string;
    status: 'open' | 'locked';
    self_deadline: string | null;
    council_deadline: string | null;
  };
  template: EvalTemplate;
  status: FormStatus;
  status_label: string;
  user_id: string;
  full_name: string;
  staff_code: string | null;
  job_title: string | null;
  department_name: string | null;
  is_manager: boolean;
  months_worked: number;
  part_year_excused: boolean;
  discipline: boolean;
  discipline_note: string | null;
  coefficient: string;
  coefficient_reason: string | null;
  self_class: EvalClass | null;
  unit_class: EvalClass | null;
  unit_class_reason: string | null;
  nd90: Record<Nd90Key, string | null>;
  council_comment: string | null;
  return_reason: string | null;
  submitted_at: string | null;
  reviewed_at: string | null;
  reviewed_by_name: string | null;
  finalized_at: string | null;
  finalized_by_name: string | null;
  groups: EvalGroup[];
  bonus: EvalBonus[];
  self: EvalSide;
  council: EvalSide;
  suggested_class: EvalClass | null;
  suggested_reason: string;
  can_edit_self: boolean;
  can_review: boolean;
  can_return: boolean;
  can_finalize: boolean;
}

export interface EvalPeriod {
  id: string;
  year: number;
  title: string;
  status: 'open' | 'locked';
  template: EvalTemplate;
  self_deadline: string | null;
  council_deadline: string | null;
  excellent_quota_pct: number;
  council: { id: string; full_name: string }[];
  locked_at: string | null;
  can_manage: boolean;
  can_view_all: boolean;
  can_finalize: boolean;
}

export interface OverviewRow {
  user_id: string;
  full_name: string;
  department_name: string | null;
  form_id: string | null;
  status: FormStatus | null;
  status_label: string;
  self_final?: string | null;
  council_final?: string | null;
  bonus?: string | null;
  coefficient?: string | null;
  self_class?: EvalClass | null;
  suggested_class?: EvalClass | null;
  unit_class?: EvalClass | null;
}
export interface EvalOverview {
  period: EvalPeriod;
  rows: OverviewRow[];
  quotas: { template: EvalTemplate; excellent: number; good: number; allowed: number; ok: boolean }[];
  counts: { total: number; missing: number; not_finalized: number; finalized: number };
  can_lock: boolean;
}

export interface Evidence {
  id: string;
  file_name: string;
  mime: string | null;
  size: number;
  uploaded_at: string;
  uploaded_by_name: string | null;
}

const BASE = '/staff-evaluations';

export const listTemplates = () => apiGet<EvalTemplate[]>(`${BASE}/templates`);
export const listPeriods = () => apiGet<EvalPeriod[]>(`${BASE}/periods`);
export const createPeriod = (body: {
  year: number;
  template_id: string;
  title?: string;
  self_deadline?: string | null;
  council_deadline?: string | null;
  excellent_quota_pct?: number;
}) => apiPost<EvalPeriod>(`${BASE}/periods`, body);
export const updatePeriod = (
  id: string,
  body: Partial<{
    title: string;
    self_deadline: string | null;
    council_deadline: string | null;
    excellent_quota_pct: number;
    council_user_ids: string[];
  }>,
) => apiPatch<EvalPeriod>(`${BASE}/periods/${id}`, body);
export const getOverview = (periodId: string) => apiGet<EvalOverview>(`${BASE}/periods/${periodId}/overview`);
export const lockPeriod = (periodId: string, unlock = false, allowMissing = false) =>
  unlock
    ? apiPost<EvalPeriod>(`${BASE}/periods/${periodId}/unlock`)
    : apiPost<EvalPeriod>(`${BASE}/periods/${periodId}/lock`, { allow_missing: allowMissing });
export async function exportPeriod(periodId: string) {
  const { blob, filename } = await apiDownload(`${BASE}/periods/${periodId}/export.xlsx`);
  saveBlob(blob, filename);
}
export const getMyForm = (periodId: string) => apiGet<EvalForm | null>(`${BASE}/periods/${periodId}/my`);
export const startMyForm = (periodId: string) => apiPost<EvalForm>(`${BASE}/periods/${periodId}/my`);
export const getForm = (formId: string) => apiGet<EvalForm>(`${BASE}/forms/${formId}`);

export interface LevelChoice {
  criterion_id: string;
  level_id: string | null;
}
export const saveSelf = (
  formId: string,
  body: Partial<{
    items: LevelChoice[];
    bonus: { description: string; self_points: number }[];
    staff_code: string | null;
    job_title: string | null;
    department_name: string | null;
    is_manager: boolean;
    months_worked: number;
    part_year_excused: boolean;
    self_class: EvalClass | null;
    nd90: Partial<Record<Nd90Key, string | null>>;
  }>,
) => apiPut<EvalForm>(`${BASE}/forms/${formId}/self`, body);
export const submitForm = (formId: string) => apiPost<EvalForm>(`${BASE}/forms/${formId}/submit`);
export const saveCouncil = (
  formId: string,
  body: Partial<{
    items: LevelChoice[];
    bonus: { id?: string; description?: string; council_points: number | null }[];
    coefficient: number;
    coefficient_reason: string | null;
    discipline: boolean;
    discipline_note: string | null;
    months_worked: number;
    part_year_excused: boolean;
    unit_class: EvalClass | null;
    unit_class_reason: string | null;
    council_comment: string | null;
  }>,
) => apiPut<EvalForm>(`${BASE}/forms/${formId}/council`, body);
export const completeReview = (formId: string) => apiPost<EvalForm>(`${BASE}/forms/${formId}/review`);
export const returnForm = (formId: string, reason: string) =>
  apiPost<EvalForm>(`${BASE}/forms/${formId}/return`, { reason });
export const finalizeForm = (formId: string, undo = false) =>
  apiPost<EvalForm>(`${BASE}/forms/${formId}/${undo ? 'unfinalize' : 'finalize'}`);

export const listEvidence = (formId: string, criterionId: string) =>
  apiGet<Evidence[]>(`${BASE}/forms/${formId}/criteria/${criterionId}/evidence`);
export const uploadEvidence = (formId: string, criterionId: string, file: File) =>
  apiUpload<Evidence>(`${BASE}/forms/${formId}/criteria/${criterionId}/evidence`, file, 'file');
export const deleteEvidence = (formId: string, attachmentId: string) =>
  apiDelete(`${BASE}/forms/${formId}/evidence/${attachmentId}`);
/** Tải minh chứng qua đường tải tệp chung (có kiểm quyền + ghi nhật ký). */
export async function openEvidence(attachmentId: string) {
  const r = await apiGet<{ download_url: string }>(`/attachments/${attachmentId}`);
  window.open(r.download_url, '_blank', 'noopener');
}

// ── Tính điểm phía giao diện — GIỐNG HỆT staff_eval_scoring.py ──────
// Tính bằng số nguyên (phần trăm điểm) để không lệch số thực khi cộng 0.1 + 0.2.
const toCents = (s: string | number) => Math.round(Number(s) * 100);
const SCALE_MAX = 100 * 100;

/** Tổng điểm cuối: min(100, ban đầu + min(cộng, trần)) × hệ số, làm tròn 1 lần, nửa lên. */
export function computeFinal(baseCents: number, bonusCents: number, bonusMax: string, coefficient: string) {
  const bonus = Math.min(bonusCents, toCents(bonusMax));
  const total = Math.min(SCALE_MAX, baseCents + bonus);
  const coefMilli = Math.round(Number(coefficient) * 1000);
  const scaled = total * coefMilli; // đơn vị 1e-5 điểm
  const final = Math.floor((scaled + 5000) / 10000); // làm tròn nửa lên tới 0,1
  return { bonus, total, final: final / 10 };
}

export function classByScore(score: number): EvalClass {
  if (score >= 90) return 'excellent';
  if (score >= 70) return 'good';
  if (score >= 50) return 'pass';
  return 'fail';
}

export const centsToStr = (c: number) => {
  const v = c / 100;
  return Number.isInteger(v * 10) ? v.toFixed(1) : String(v);
};
export { toCents };
