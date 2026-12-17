/**
 * Một phiếu đánh giá: tab "Đánh giá cá nhân" (phiếu chấm) hoặc "ĐGPL theo NĐ 90/2020"
 * (phiếu văn bản) — cùng một bản nháp, nên lưu ở tab nào cũng lưu đủ.
 * Thanh nút dưới cùng theo vai: viên chức (Lưu / Nộp), Hội đồng (Lưu / Trả lại /
 * Hoàn tất đánh giá, phân loại), lãnh đạo (Chốt / Bỏ chốt).
 */
import { useState } from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge, type BadgeTone } from '@/components/ui/Badge';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { ReasonModal } from '@/components/quarterlySampleReports/ReportActionModals';
import { useToast } from '@/context/ToastContext';
import { describeError } from '@/lib/errors';
import { formatDate, formatDateTime } from '@/lib/format';
import * as api from '@/api/staffEvaluations';
import { councilBody, selfBody, useEvalDraft, type EvalDraft } from './useEvalDraft';
import { ScoreSheet } from './ScoreSheet';
import { Nd90Sheet } from './Nd90Sheet';

export const STATUS_TONE: Record<api.FormStatus, BadgeTone> = {
  draft: 'pending',
  submitted: 'info',
  returned: 'warning',
  reviewed: 'info',
  finalized: 'success',
};

function Stat({ label, value, accent, small }: { label: string; value: string; accent?: boolean; small?: boolean }) {
  return (
    <div className="min-w-[96px] rounded-lg bg-plate px-3 py-1.5">
      <div className="text-[11px] uppercase tracking-wide text-subink">{label}</div>
      <div className={small ? 'text-xs font-semibold leading-5 text-ink' : `text-lg font-semibold leading-6 ${accent ? 'text-blueberry' : 'text-ink'}`}>
        {value}
      </div>
    </div>
  );
}

export function EvalFormView({
  form,
  tab,
  onChanged,
}: {
  form: api.EvalForm;
  tab: 'score' | 'nd90';
  onChanged: (f?: api.EvalForm) => void;
}) {
  const toast = useToast();
  const { draft, setDraft, live, dirty } = useEvalDraft(form);
  const [busy, setBusy] = useState(false);
  const [dialog, setDialog] = useState<'submit' | 'review' | 'return' | null>(null);
  if (!draft || !live) return null;
  const set = (fn: (d: EvalDraft) => EvalDraft) => setDraft((d) => (d ? fn(d) : d));

  async function save(quiet = false): Promise<api.EvalForm | null> {
    if (!draft) return null;
    if (form.can_edit_self) return api.saveSelf(form.id, selfBody(form, draft));
    if (form.can_review) return api.saveCouncil(form.id, councilBody(form, draft));
    if (!quiet) toast.error('Bạn không sửa được phiếu này');
    return null;
  }

  async function run(fn: () => Promise<api.EvalForm | null | void>, msg: string) {
    setBusy(true);
    try {
      const f = await fn();
      toast.success(msg);
      setDialog(null);
      onChanged(f || undefined);
    } catch (err) {
      toast.error(describeError(err).title);
    } finally {
      setBusy(false);
    }
  }

  const canSave = form.can_edit_self || form.can_review;
  const suggested = live.suggested;

  return (
    <div className="flex flex-col gap-4 pb-24">
      <Card className="flex flex-col gap-3 px-4 py-3 md:flex-row md:items-center md:justify-between">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <span className="text-base font-semibold text-ink">{form.full_name}</span>
          <Badge tone={STATUS_TONE[form.status]} dot>
            {form.status_label}
          </Badge>
          {form.period.status === 'locked' && <Badge tone="muted">Kỳ đã khoá</Badge>}
          <span className="w-full text-xs text-subink">
            {[form.job_title, form.department_name].filter(Boolean).join(' · ') || form.template.name}
            {form.period.self_deadline && form.can_edit_self && ` · Hạn tự đánh giá ${formatDate(form.period.self_deadline)}`}
          </span>
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Stat label="Tự chấm" value={live.self.final.toFixed(1)} />
          <Stat label="Hội đồng" value={live.council.final.toFixed(1)} accent />
          <Stat
            label="Gợi ý theo điểm"
            value={!live.council.complete ? 'Chưa chấm đủ' : suggested ? api.CLASS_LABELS[suggested] : 'Không xếp loại'}
            small
          />
          <Stat label="Viện đề xuất" value={form.unit_class ? api.CLASS_LABELS[form.unit_class] : '—'} small />
        </div>
      </Card>

      {form.status === 'returned' && form.return_reason && (
        <div className="rounded-lg border border-warning/30 bg-warning/5 p-3 text-sm">
          <p className="font-medium text-warning">
            <AlertTriangle size={14} className="mr-1 inline" /> Hội đồng đã trả lại phiếu
          </p>
          <p className="mt-1 whitespace-pre-line">{form.return_reason}</p>
        </div>
      )}
      {form.status === 'finalized' && (
        <p className="flex items-center gap-1.5 text-sm text-success">
          <CheckCircle2 size={14} /> Đã chốt bởi {form.finalized_by_name ?? '—'} lúc{' '}
          {formatDateTime(form.finalized_at ?? undefined)}
        </p>
      )}

      {tab === 'score' ? (
        <ScoreSheet form={form} draft={draft} setDraft={set} live={live} onReload={() => onChanged()} />
      ) : (
        <Nd90Sheet form={form} draft={draft} setDraft={set} suggested={suggested} />
      )}

      {(canSave || form.can_finalize || form.can_return) && (
        <div className="fixed inset-x-0 bottom-0 z-20 border-t border-hairline bg-surface/95 px-4 py-3 backdrop-blur">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-end gap-2">
            {dirty && <span className="mr-auto text-sm text-warning">Có thay đổi chưa lưu</span>}
            {canSave && (
              <Button variant="secondary" onClick={() => run(() => save(), 'Đã lưu')} loading={busy && !dialog} disabled={!dirty}>
                Lưu thay đổi
              </Button>
            )}
            {form.can_edit_self && (
              <Button onClick={() => setDialog('submit')} disabled={busy}>
                Nộp phiếu cho Hội đồng
              </Button>
            )}
            {form.can_return && (
              <Button variant="secondary" onClick={() => setDialog('return')} disabled={busy}>
                Trả lại
              </Button>
            )}
            {form.can_review && form.status === 'submitted' && (
              <Button onClick={() => setDialog('review')} disabled={busy}>
                Hoàn tất đánh giá, phân loại
              </Button>
            )}
            {form.can_finalize && form.status === 'reviewed' && (
              <Button onClick={() => run(() => api.finalizeForm(form.id), 'Đã chốt kết quả')} loading={busy}>
                Chốt kết quả
              </Button>
            )}
            {form.can_finalize && form.status === 'finalized' && (
              <Button variant="secondary" onClick={() => run(() => api.finalizeForm(form.id, true), 'Đã bỏ chốt')} loading={busy}>
                Bỏ chốt
              </Button>
            )}
          </div>
        </div>
      )}

      <ConfirmDialog
        open={dialog === 'submit'}
        onClose={() => setDialog(null)}
        onConfirm={() =>
          run(async () => {
            if (dirty) await save(true);
            return api.submitForm(form.id);
          }, 'Đã nộp phiếu cho Hội đồng')
        }
        title="Nộp phiếu tự đánh giá"
        message={`Tự chấm ${live.self.final.toFixed(1)} điểm, tự xếp loại: ${
          draft.self_class ? api.CLASS_LABELS[draft.self_class] : 'chưa chọn (tab ĐGPL, mục II.2)'
        }. Sau khi nộp sẽ không sửa được cho tới khi Hội đồng trả lại.`}
        confirmText="Nộp phiếu"
        tone="primary"
        loading={busy}
      />
      <ConfirmDialog
        open={dialog === 'review'}
        onClose={() => setDialog(null)}
        onConfirm={() =>
          run(async () => {
            if (dirty) await save(true);
            return api.completeReview(form.id);
          }, 'Đã hoàn tất đánh giá, phân loại')
        }
        title="Hoàn tất đánh giá, phân loại"
        message={`Hội đồng chấm ${live.council.final.toFixed(1)} điểm; Viện đề xuất: ${
          draft.unit_class ? api.CLASS_LABELS[draft.unit_class] : 'chưa chọn (tab ĐGPL, mục IV)'
        }.`}
        confirmText="Hoàn tất"
        tone="primary"
        loading={busy}
      />
      {dialog === 'return' && (
        <ReasonModal
          title="Trả lại phiếu"
          description={`Phiếu của ${form.full_name} về lại người được đánh giá để sửa và nộp lại.`}
          confirmText="Trả lại"
          loading={busy}
          onClose={() => setDialog(null)}
          onConfirm={(reason) => run(() => api.returnForm(form.id, reason), 'Đã trả lại phiếu')}
        />
      )}
    </div>
  );
}
