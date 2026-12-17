/**
 * Bản nháp phiếu đánh giá đang sửa trên màn hình + điểm tính trực tiếp.
 * Hai tab (Phiếu chấm, Phiếu ĐGPL NĐ 90) dùng CHUNG một bản nháp, nên lưu ở tab nào
 * cũng lưu đủ cả hai.
 */
import { useEffect, useMemo, useState } from 'react';
import * as api from '@/api/staffEvaluations';

export interface BonusDraft {
  id?: string;
  description: string;
  self_points: string;
  council_points: string | null;
}

export interface EvalDraft {
  selfSel: Record<string, string | null>;
  councilSel: Record<string, string | null>; // null = đồng ý mức tự chấm
  bonus: BonusDraft[];
  staff_code: string;
  job_title: string;
  department_name: string;
  is_manager: boolean;
  months_worked: number;
  part_year_excused: boolean;
  self_class: api.EvalClass | null;
  nd90: Record<api.Nd90Key, string>;
  coefficient: string;
  coefficient_reason: string;
  discipline: boolean;
  discipline_note: string;
  unit_class: api.EvalClass | null;
  unit_class_reason: string;
  council_comment: string;
}

export function draftFromForm(f: api.EvalForm): EvalDraft {
  const selfSel: Record<string, string | null> = {};
  const councilSel: Record<string, string | null> = {};
  for (const g of f.groups)
    for (const c of g.criteria) {
      selfSel[c.id] = c.self_level_id;
      councilSel[c.id] = c.council_level_id;
    }
  const nd90 = {} as Record<api.Nd90Key, string>;
  for (const [k, v] of Object.entries(f.nd90)) nd90[k as api.Nd90Key] = v ?? '';
  return {
    selfSel,
    councilSel,
    bonus: f.bonus.map((b) => ({ ...b })),
    staff_code: f.staff_code ?? '',
    job_title: f.job_title ?? '',
    department_name: f.department_name ?? '',
    is_manager: f.is_manager,
    months_worked: f.months_worked,
    part_year_excused: f.part_year_excused,
    self_class: f.self_class,
    nd90,
    coefficient: String(Number(f.coefficient)), // "1.000" → "1"
    coefficient_reason: f.coefficient_reason ?? '',
    discipline: f.discipline,
    discipline_note: f.discipline_note ?? '',
    unit_class: f.unit_class,
    unit_class_reason: f.unit_class_reason ?? '',
    council_comment: f.council_comment ?? '',
  };
}

export interface LiveSide {
  groups: Record<string, number>; // cents
  base: number; // cents
  bonus: number; // cents, đã áp trần
  total: number; // cents, ≤ 100
  final: number; // điểm, 1 chữ số
  complete: boolean;
}

export function useEvalDraft(form: api.EvalForm | null) {
  const [draft, setDraft] = useState<EvalDraft | null>(form ? draftFromForm(form) : null);
  // Mỗi lần server trả phiếu mới (sau lưu / chuyển trạng thái) thì lấy lại bản chuẩn.
  useEffect(() => setDraft(form ? draftFromForm(form) : null), [form]);

  const live = useMemo(() => {
    if (!form || !draft) return null;
    const levelPts = new Map<string, number>();
    for (const g of form.groups) for (const c of g.criteria) for (const lv of c.levels) levelPts.set(lv.id, api.toCents(lv.points));
    const side = (pick: (critId: string) => string | null, bonusCents: number): LiveSide => {
      const groups: Record<string, number> = {};
      let base = 0;
      let complete = true;
      for (const g of form.groups) {
        let s = 0;
        for (const c of g.criteria) {
          const lv = pick(c.id);
          if (lv) s += levelPts.get(lv) ?? 0;
          else complete = false;
        }
        groups[g.code] = s;
        base += s;
      }
      const r = api.computeFinal(base, bonusCents, form.template.bonus_max, draft.coefficient || '1');
      return { groups, base, bonus: r.bonus, total: r.total, final: r.final, complete };
    };
    const selfBonus = draft.bonus.reduce((a, b) => a + api.toCents(b.self_points || 0), 0);
    const councilBonus = draft.bonus.reduce(
      (a, b) => a + api.toCents(b.council_points ?? b.self_points ?? 0),
      0,
    );
    const self = side((id) => draft.selfSel[id] ?? null, selfBonus);
    const council = side((id) => draft.councilSel[id] ?? draft.selfSel[id] ?? null, councilBonus);
    let suggested: api.EvalClass | null = api.classByScore(council.final);
    if (draft.discipline) suggested = 'fail';
    else if (draft.months_worked < 6 && !draft.part_year_excused) suggested = null;
    return { self, council, suggested, selfBonusRaw: selfBonus };
  }, [form, draft]);

  const dirty = useMemo(
    () => !!form && !!draft && JSON.stringify(draftFromForm(form)) !== JSON.stringify(draft),
    [form, draft],
  );

  return { draft, setDraft, live, dirty };
}

/** Gói bản nháp thành body gửi server theo vai của người đang sửa. */
export function selfBody(form: api.EvalForm, d: EvalDraft) {
  const items: api.LevelChoice[] = [];
  for (const g of form.groups) for (const c of g.criteria) items.push({ criterion_id: c.id, level_id: d.selfSel[c.id] ?? null });
  return {
    items,
    bonus: d.bonus
      .filter((b) => b.description.trim() || Number(b.self_points))
      .map((b) => ({ description: b.description.trim(), self_points: Number(b.self_points || 0) })),
    staff_code: d.staff_code.trim() || null,
    job_title: d.job_title.trim() || null,
    department_name: d.department_name.trim() || null,
    is_manager: d.is_manager,
    months_worked: d.months_worked,
    part_year_excused: d.part_year_excused,
    self_class: d.self_class,
    nd90: Object.fromEntries(Object.entries(d.nd90).map(([k, v]) => [k, v.trim() || null])),
  };
}

export function councilBody(form: api.EvalForm, d: EvalDraft) {
  const items: api.LevelChoice[] = [];
  for (const g of form.groups) for (const c of g.criteria) items.push({ criterion_id: c.id, level_id: d.councilSel[c.id] ?? null });
  return {
    items,
    bonus: d.bonus.map((b) =>
      b.id
        ? { id: b.id, council_points: b.council_points === null || b.council_points === '' ? null : Number(b.council_points) }
        : { description: b.description.trim(), council_points: Number(b.council_points || 0) },
    ),
    coefficient: Number(d.coefficient || 1),
    coefficient_reason: d.coefficient_reason.trim() || null,
    discipline: d.discipline,
    discipline_note: d.discipline_note.trim() || null,
    months_worked: d.months_worked,
    part_year_excused: d.part_year_excused,
    unit_class: d.unit_class,
    unit_class_reason: d.unit_class_reason.trim() || null,
    council_comment: d.council_comment.trim() || null,
  };
}
