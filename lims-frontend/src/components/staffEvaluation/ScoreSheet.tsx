/**
 * Phiếu chấm điểm — bám bố cục hệ thống đánh giá của Trường: đầu bảng xanh lá, dòng
 * nhóm màu vàng (thu gọn được), khối tiêu chí nền xanh dương, mỗi mức một dòng với hai
 * nút chọn "Cá nhân tự chấm" / "Hội đồng", cột minh chứng, cuối bảng là các dòng tổng.
 *
 * Cột Hội đồng để trống ở tiêu chí nào = đồng ý mức tự chấm (hiện mờ). Hội đồng chọn khác
 * mức tự chấm thì ô đó được tô viền cam để người đọc thấy ngay chỗ lệch.
 */
import { Fragment, useState } from 'react';
import { ChevronDown, ChevronRight, Info, Paperclip, Plus, Trash2 } from 'lucide-react';
import * as api from '@/api/staffEvaluations';
import { cn } from '@/lib/cn';
import type { BonusDraft, EvalDraft, LiveSide } from './useEvalDraft';
import { EvidenceModal } from './EvidenceModal';

const HEAD = 'bg-[#43913f] text-white';
const GROUP_ROW = 'bg-[#fffbd6]';
const CRIT_BG = 'bg-[#b8cdf0]';
const BORDER = 'border-[#cfe2c8]';

function HintIcon({ text }: { text: string | null }) {
  if (!text) return null;
  return (
    <span title={text} className="ml-1 inline-flex cursor-help align-middle text-ink/80">
      <Info size={15} />
    </span>
  );
}

/** Nút chọn vẽ tay: chỉ-xem vẫn hiện rõ mức đã chọn (radio "disabled" của trình duyệt
 *  bị tô xám, khó đọc), giống hệ thống của Trường — vòng trắng, đã chọn thì có chấm xanh. */
function Radio({
  checked,
  disabled,
  faded,
  diff,
  onChange,
  label,
}: {
  checked: boolean;
  disabled: boolean;
  faded?: boolean;
  diff?: boolean;
  onChange: () => void;
  label: string;
}) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={onChange}
      className={cn(
        'inline-flex h-[22px] w-[22px] items-center justify-center rounded-full border-2 bg-white align-middle transition-colors',
        checked ? 'border-[#6aa86a]' : 'border-[#a9b8a9]',
        !disabled && 'cursor-pointer hover:border-[#2e7d32]',
        disabled && 'cursor-default',
        diff && checked && 'ring-2 ring-warning ring-offset-1',
      )}
    >
      {checked && <span className={cn('h-3 w-3 rounded-full bg-[#5c9e5c]', faded && 'opacity-45')} />}
    </button>
  );
}

export function ScoreSheet({
  form,
  draft,
  setDraft,
  live,
  onReload,
}: {
  form: api.EvalForm;
  draft: EvalDraft;
  setDraft: (fn: (d: EvalDraft) => EvalDraft) => void;
  live: { self: LiveSide; council: LiveSide };
  onReload: () => void;
}) {
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
  const [bonusOpen, setBonusOpen] = useState(draft.bonus.length > 0);
  const [evidenceFor, setEvidenceFor] = useState<api.EvalCriterion | null>(null);
  const editSelf = form.can_edit_self;
  const editCouncil = form.can_review;

  const pickSelf = (cid: string, lid: string) =>
    setDraft((d) => ({ ...d, selfSel: { ...d.selfSel, [cid]: lid } }));
  const pickCouncil = (cid: string, lid: string) =>
    setDraft((d) => ({
      ...d,
      // chọn lại đúng mức tự chấm = bỏ chấm riêng (đồng ý)
      councilSel: { ...d.councilSel, [cid]: d.selfSel[cid] === lid ? null : lid },
    }));
  const setBonus = (i: number, patch: Partial<BonusDraft>) =>
    setDraft((d) => ({ ...d, bonus: d.bonus.map((b, j) => (j === i ? { ...b, ...patch } : b)) }));

  const cell = cn('border px-3 py-2.5', BORDER);
  const num = (c: number) => api.centsToStr(c);

  return (
    <div className="overflow-x-auto rounded-lg border border-[#cfe2c8] bg-white">
      <table className="w-full min-w-[960px] border-collapse text-[15px] text-ink">
        <thead>
          <tr className={HEAD}>
            <th rowSpan={2} className={cn(cell, 'w-[110px] font-semibold')}>
              Tiêu chuẩn
              <br />
              Tiêu chí
            </th>
            <th rowSpan={2} className={cn(cell, 'font-semibold')}>Nội dung</th>
            <th rowSpan={2} className={cn(cell, 'w-[110px] font-semibold')}>
              Điểm
              <br />
              Quy định
            </th>
            <th colSpan={2} className={cn(cell, 'h-1 p-0')} />
            <th rowSpan={2} className={cn(cell, 'w-[100px] font-semibold')}>
              Minh
              <br />
              chứng
            </th>
          </tr>
          <tr className={HEAD}>
            <th className={cn(cell, 'w-[115px] text-sm font-semibold')}>
              Cá nhân
              <br />
              Tự chấm
            </th>
            <th className={cn(cell, 'w-[115px] text-sm font-semibold')}>
              Hội đồng
              <br />
              ĐGKQTHCV
              <br />
              đơn vị
            </th>
          </tr>
        </thead>
        <tbody>
          {form.groups.map((g) => {
            const closed = collapsed[g.id];
            return (
              <Fragment key={g.id}>
                <tr className={GROUP_ROW}>
                  <td className={cn(cell, 'text-center font-semibold')}>{g.code}</td>
                  <td className={cn(cell, 'font-semibold')}>
                    <button
                      type="button"
                      onClick={() => setCollapsed((c) => ({ ...c, [g.id]: !c[g.id] }))}
                      className="inline-flex items-center gap-2 text-left"
                    >
                      {closed ? <ChevronRight size={16} /> : <ChevronDown size={16} />}
                      {g.title}
                    </button>
                  </td>
                  <td className={cn(cell, 'text-center font-semibold')}>{Number(g.max_points)}</td>
                  <td className={cn(cell, 'text-center font-semibold')}>{num(live.self.groups[g.code] ?? 0)}</td>
                  <td className={cn(cell, 'text-center font-semibold')}>{num(live.council.groups[g.code] ?? 0)}</td>
                  <td className={cell} />
                </tr>
                {!closed &&
                  g.criteria.map((c) => {
                    const selfLv = draft.selfSel[c.id] ?? null;
                    const councilOwn = draft.councilSel[c.id] ?? null;
                    const councilLv = councilOwn ?? selfLv;
                    return (
                      <Fragment key={c.id}>
                        <tr className={CRIT_BG}>
                          <td rowSpan={c.levels.length + 1} className={cn(cell, 'text-center align-middle')}>
                            {c.code}
                          </td>
                          <td className={cn(cell, 'font-semibold italic')}>
                            {c.title}
                            <HintIcon text={c.hint} />
                          </td>
                          <td className={cn(cell, 'text-center font-semibold italic')}>{Number(c.max_points)}</td>
                          <td className={cell} />
                          <td className={cell} />
                          <td rowSpan={c.levels.length + 1} className={cn(cell, 'text-center align-middle')}>
                            <button
                              type="button"
                              onClick={() => setEvidenceFor(c)}
                              title="Minh chứng"
                              className={cn(
                                'inline-flex items-center gap-1 rounded-md border bg-white px-2.5 py-1 text-sm',
                                c.evidence_count ? 'border-[#43913f] text-[#2e7d32]' : 'border-transparent bg-transparent text-ink/50 hover:border-[#43913f]',
                              )}
                            >
                              <Paperclip size={15} />
                              {c.evidence_count || (editSelf ? '+' : '')}
                            </button>
                          </td>
                        </tr>
                        {c.levels.map((lv) => (
                          <tr key={lv.id} className={CRIT_BG}>
                            <td className={cn(cell, 'border-dashed')}>
                              {lv.label}
                              <HintIcon text={lv.hint} />
                            </td>
                            <td className={cn(cell, 'border-dashed text-center')}>{Number(lv.points)}</td>
                            <td className={cn(cell, 'border-dashed text-center')}>
                              <Radio
                                label={`Tự chấm ${c.code}: ${lv.label}`}
                                checked={selfLv === lv.id}
                                disabled={!editSelf}
                                onChange={() => pickSelf(c.id, lv.id)}
                              />
                            </td>
                            <td className={cn(cell, 'border-dashed text-center')}>
                              <Radio
                                label={`Hội đồng ${c.code}: ${lv.label}`}
                                checked={councilLv === lv.id}
                                disabled={!editCouncil}
                                faded={!councilOwn}
                                diff={!!councilOwn && councilOwn !== selfLv}
                                onChange={() => pickCouncil(c.id, lv.id)}
                              />
                            </td>
                          </tr>
                        ))}
                      </Fragment>
                    );
                  })}
              </Fragment>
            );
          })}

          {/* ── Tổng ── */}
          <tr>
            <td colSpan={2} className={cn(cell, 'text-center text-lg font-bold text-[#2e7d32]')}>Tổng điểm ban đầu</td>
            <td className={cn(cell, 'text-center text-lg font-bold text-[#2e7d32]')}>100</td>
            <td className={cn(cell, 'text-center text-lg font-bold text-[#2e7d32]')}>{num(live.self.base)}</td>
            <td className={cn(cell, 'text-center text-lg font-bold text-[#2e7d32]')}>{num(live.council.base)}</td>
            <td className={cell} />
          </tr>
          <tr>
            <td className={cn(cell, 'text-center')}>{form.groups.length + 1}</td>
            <td className={cell}>
              <button type="button" onClick={() => setBonusOpen((o) => !o)} className="inline-flex items-center gap-2">
                {bonusOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                Điểm cộng
              </button>
            </td>
            <td className={cn(cell, 'text-center')}>{Number(form.template.bonus_max)}</td>
            <td className={cn(cell, 'text-center')}>{num(live.self.bonus)}</td>
            <td className={cn(cell, 'text-center')}>{num(live.council.bonus)}</td>
            <td className={cell} />
          </tr>
          {bonusOpen && (
            <>
              {draft.bonus.map((b, i) => (
                <tr key={b.id ?? `new-${i}`}>
                  <td className={cell} />
                  <td className={cell}>
                    {editSelf || (editCouncil && !b.id) ? (
                      <input
                        value={b.description}
                        onChange={(e) => setBonus(i, { description: e.target.value })}
                        placeholder="Nội dung điểm cộng (vd: Bài báo ISI/Scopus, giải thưởng…)"
                        className="w-full rounded-md border border-hairline px-2 py-1.5"
                      />
                    ) : (
                      b.description
                    )}
                  </td>
                  <td className={cell} />
                  <td className={cn(cell, 'text-center')}>
                    {editSelf ? (
                      <input
                        type="number"
                        min={0}
                        step={0.25}
                        value={b.self_points}
                        onChange={(e) => setBonus(i, { self_points: e.target.value })}
                        className="w-20 rounded-md border border-hairline px-2 py-1 text-center"
                      />
                    ) : (
                      Number(b.self_points)
                    )}
                  </td>
                  <td className={cn(cell, 'text-center')}>
                    {editCouncil ? (
                      <input
                        type="number"
                        min={0}
                        step={0.25}
                        value={b.council_points ?? ''}
                        placeholder={String(Number(b.self_points))}
                        onChange={(e) => setBonus(i, { council_points: e.target.value === '' ? null : e.target.value })}
                        className="w-20 rounded-md border border-hairline px-2 py-1 text-center"
                      />
                    ) : (
                      Number(b.council_points ?? b.self_points)
                    )}
                  </td>
                  <td className={cn(cell, 'text-center')}>
                    {(editSelf || (editCouncil && !b.id)) && (
                      <button
                        type="button"
                        aria-label="Xoá khoản cộng"
                        onClick={() => setDraft((d) => ({ ...d, bonus: d.bonus.filter((_, j) => j !== i) }))}
                        className="text-ink/50 hover:text-overdue"
                      >
                        <Trash2 size={15} />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {(editSelf || editCouncil) && (
                <tr>
                  <td className={cell} />
                  <td colSpan={5} className={cell}>
                    <button
                      type="button"
                      onClick={() =>
                        setDraft((d) => ({
                          ...d,
                          bonus: [...d.bonus, { description: '', self_points: '0', council_points: editCouncil ? '0' : null }],
                        }))
                      }
                      className="inline-flex items-center gap-1 text-sm font-medium text-[#2e7d32]"
                    >
                      <Plus size={14} /> Thêm khoản điểm cộng (tối đa {Number(form.template.bonus_max)} điểm)
                    </button>
                  </td>
                </tr>
              )}
            </>
          )}
          <tr>
            <td colSpan={3} className={cn(cell, 'text-center text-lg font-bold text-[#2e7d32]')}>Tổng điểm đánh giá</td>
            <td className={cn(cell, 'text-center text-lg font-bold text-[#2e7d32]')}>{num(live.self.total)}</td>
            <td className={cn(cell, 'text-center text-lg font-bold text-[#2e7d32]')}>{num(live.council.total)}</td>
            <td className={cell} />
          </tr>
          <tr>
            <td colSpan={3} className={cn(cell, 'text-center text-lg font-bold text-[#2e7d32]')}>
              Hệ số điều chỉnh
              <HintIcon text="Mặc định 1. Chỉ Hội đồng đặt, trong khoảng (0; 1], khác 1 phải ghi lý do." />
            </td>
            <td className={cn(cell, 'text-center text-lg font-bold')}>{Number(draft.coefficient)}</td>
            <td className={cn(cell, 'text-center text-lg font-bold')}>
              {editCouncil ? (
                <input
                  type="number"
                  min={0.1}
                  max={1}
                  step={0.05}
                  value={draft.coefficient}
                  onChange={(e) => setDraft((d) => ({ ...d, coefficient: e.target.value }))}
                  className="w-20 rounded-md border border-hairline px-2 py-1 text-center"
                />
              ) : (
                Number(draft.coefficient)
              )}
            </td>
            <td className={cell} />
          </tr>
          {editCouncil && Number(draft.coefficient) !== 1 && (
            <tr>
              <td colSpan={3} className={cn(cell, 'text-right text-sm text-subink')}>Lý do hệ số (bắt buộc)</td>
              <td colSpan={3} className={cell}>
                <input
                  value={draft.coefficient_reason}
                  onChange={(e) => setDraft((d) => ({ ...d, coefficient_reason: e.target.value }))}
                  className="w-full rounded-md border border-hairline px-2 py-1.5"
                />
              </td>
            </tr>
          )}
          <tr>
            <td colSpan={3} className={cn(cell, 'text-center text-xl font-bold text-[#2e7d32]')}>Tổng điểm cuối cùng</td>
            <td className={cn(cell, 'text-center text-xl font-bold text-[#2e7d32]')}>{live.self.final.toFixed(1)}</td>
            <td className={cn(cell, 'text-center text-xl font-bold text-[#2e7d32]')}>{live.council.final.toFixed(1)}</td>
            <td className={cell} />
          </tr>
        </tbody>
      </table>
      {form.template.source && <p className="border-t border-hairline px-4 py-3 text-sm text-subink">Nhập từ {form.template.source}</p>}
      {evidenceFor && (
        <EvidenceModal form={form} criterion={evidenceFor} onClose={() => setEvidenceFor(null)} onChanged={onReload} />
      )}
    </div>
  );
}
