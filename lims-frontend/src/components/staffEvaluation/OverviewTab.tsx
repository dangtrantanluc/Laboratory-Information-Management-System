/**
 * Tổng hợp toàn Viện trong một kỳ — Hội đồng, lãnh đạo, Văn phòng.
 * Bấm một dòng để mở phiếu của người đó. Thẻ tỷ lệ cho biết số đề xuất Hoàn thành xuất sắc
 * so với mức tối đa (20% / 25% số Hoàn thành tốt, theo từng bộ tiêu chí).
 */
import { useState } from 'react';
import { Download, Lock, LockOpen } from 'lucide-react';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { DataTable, type Column } from '@/components/ui/DataTable';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { ErrorState } from '@/components/ui/States';
import { useToast } from '@/context/ToastContext';
import { useAsync } from '@/lib/useAsync';
import { describeError } from '@/lib/errors';
import * as api from '@/api/staffEvaluations';
import { STATUS_TONE } from './EvalFormView';

const short: Record<api.EvalClass, string> = {
  excellent: 'Xuất sắc',
  good: 'Tốt',
  pass: 'Hoàn thành',
  fail: 'Không HT',
};

export function OverviewTab({ periodId, onOpen }: { periodId: string; onOpen: (formId: string) => void }) {
  const toast = useToast();
  const { data, loading, error, reload } = useAsync(() => api.getOverview(periodId), [periodId]);
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState<'lock' | 'unlock' | null>(null);

  async function run(fn: () => Promise<unknown>, msg: string) {
    setBusy(true);
    try {
      await fn();
      toast.success(msg);
      setConfirm(null);
      reload();
    } catch (err) {
      toast.error(describeError(err).title);
    } finally {
      setBusy(false);
    }
  }

  if (error) return <ErrorState error={error} onRetry={reload} />;
  const p = data?.period;
  const columns: Column<api.OverviewRow>[] = [
    { key: 'stt', header: 'STT', align: 'center', render: (_r, i) => i + 1 },
    {
      key: 'name',
      header: 'Họ và tên',
      sortValue: (r) => r.full_name,
      render: (r) => (
        <div>
          <p className="font-semibold text-ink">{r.full_name}</p>
          <p className="text-xs text-subink">{r.department_name ?? '—'}</p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Trạng thái',
      sortValue: (r) => r.status ?? '',
      render: (r) => (
        <Badge tone={r.status ? STATUS_TONE[r.status] : 'neutral'} dot>
          {r.status_label}
        </Badge>
      ),
    },
    { key: 'self', header: 'Tự chấm', align: 'center', sortValue: (r) => Number(r.self_final ?? -1), render: (r) => r.self_final ?? '—' },
    {
      key: 'council',
      header: 'Hội đồng',
      align: 'center',
      sortValue: (r) => Number(r.council_final ?? -1),
      render: (r) => <b>{r.council_final ?? '—'}</b>,
    },
    { key: 'suggest', header: 'Gợi ý theo điểm', render: (r) => (r.suggested_class ? short[r.suggested_class] : r.form_id ? 'Không xếp loại' : '—') },
    {
      key: 'unit',
      header: 'Viện đề xuất',
      sortValue: (r) => (r.unit_class ? api.CLASS_ORDER[r.unit_class] : -1),
      render: (r) => (r.unit_class ? <b>{short[r.unit_class]}</b> : '—'),
    },
  ];

  return (
    <div className="flex flex-col gap-4">
      {p && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-subink">
            {data.counts.total} người · <b className="text-ink">{data.counts.finalized}</b> đã chốt ·{' '}
            {data.counts.not_finalized} đang xử lý · {data.counts.missing} chưa lập phiếu
          </p>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => run(() => api.exportPeriod(periodId), 'Đã tải file Excel')} loading={busy && !confirm}>
              <Download size={16} /> Xuất Excel
            </Button>
            {p.can_finalize && p.status === 'open' && (
              <Button onClick={() => setConfirm('lock')} disabled={!data.can_lock}>
                <Lock size={16} /> Khoá kỳ
              </Button>
            )}
            {p.can_finalize && p.status === 'locked' && (
              <Button variant="secondary" onClick={() => setConfirm('unlock')}>
                <LockOpen size={16} /> Mở khoá
              </Button>
            )}
          </div>
        </div>
      )}

      {data?.quotas.map((q) => (
        <div
          key={q.template.id}
          className={`rounded-lg border p-3 text-sm ${q.ok ? 'border-success/30 bg-success/5' : 'border-overdue/30 bg-overdue/5'}`}
        >
          <b>{q.template.name}</b>: {q.excellent} đề xuất Hoàn thành xuất sắc / tối đa <b>{q.allowed}</b> (
          {p?.excellent_quota_pct}% của {q.good} người Hoàn thành tốt — NĐ 233/2026 Điều 12 khoản 6)
          {!q.ok && <span className="font-semibold text-overdue"> — vượt tỷ lệ, chưa khoá kỳ được</span>}
        </div>
      ))}
      {p?.status === 'open' && p.can_finalize && data && !data.can_lock && (
        <p className="text-xs text-subink">Khoá kỳ khi mọi phiếu đã chốt và không bộ tiêu chí nào vượt tỷ lệ.</p>
      )}

      <Card>
        <DataTable
          columns={columns}
          rows={data?.rows ?? []}
          rowKey={(r) => r.user_id}
          onRowClick={(r) => r.form_id && onOpen(r.form_id)}
          loading={loading}
          pageSize={50}
        />
      </Card>

      <ConfirmDialog
        open={confirm === 'lock'}
        onClose={() => setConfirm(null)}
        onConfirm={() =>
          run(() => api.lockPeriod(periodId, false, (data?.counts.missing ?? 0) > 0), 'Đã khoá kỳ đánh giá')
        }
        title="Khoá kỳ đánh giá"
        message={
          (data?.counts.missing
            ? `Còn ${data.counts.missing} người chưa lập phiếu — họ sẽ không có kết quả trong kỳ này. ` +
              'Chỉ khoá nếu những người này không thuộc diện đánh giá năm nay. '
            : '') + 'Sau khi khoá, mọi phiếu chỉ còn xem. Kết quả dùng để nhập lên hệ thống của Trường.'
        }
        confirmText="Khoá kỳ"
        tone="primary"
        loading={busy}
      />
      <ConfirmDialog
        open={confirm === 'unlock'}
        onClose={() => setConfirm(null)}
        onConfirm={() => run(() => api.lockPeriod(periodId, true), 'Đã mở khoá kỳ')}
        title="Mở khoá kỳ đánh giá"
        message="Mở khoá để sửa kết quả. Số liệu đã nhập lên hệ thống Trường có thể không còn khớp."
        confirmText="Mở khoá"
        loading={busy}
      />
    </div>
  );
}
