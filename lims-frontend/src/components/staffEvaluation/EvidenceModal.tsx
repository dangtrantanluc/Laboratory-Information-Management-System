/** Minh chứng của MỘT tiêu chí: xem / tải lên / xoá (chỉ người được đánh giá, khi chưa nộp). */
import { useState } from 'react';
import { FileText, Trash2 } from 'lucide-react';
import { Modal } from '@/components/ui/Modal';
import { Button } from '@/components/ui/Button';
import { EmptyState, LoadingState } from '@/components/ui/States';
import { FileDrop } from '@/pages/Documents';
import { useToast } from '@/context/ToastContext';
import { useAsync } from '@/lib/useAsync';
import { describeError } from '@/lib/errors';
import { formatDateTime } from '@/lib/format';
import * as api from '@/api/staffEvaluations';

const ACCEPT = '.pdf,.png,.jpg,.jpeg,.xlsx,.xls,.docx,.doc';

export function EvidenceModal({
  form,
  criterion,
  onClose,
  onChanged,
}: {
  form: api.EvalForm;
  criterion: api.EvalCriterion;
  onClose: () => void;
  onChanged?: () => void;
}) {
  const toast = useToast();
  const { data, loading, reload } = useAsync(() => api.listEvidence(form.id, criterion.id), [form.id, criterion.id]);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const canEdit = form.can_edit_self;

  async function run(fn: () => Promise<unknown>, msg: string) {
    setBusy(true);
    try {
      await fn();
      toast.success(msg);
      reload();
      onChanged?.();
    } catch (err) {
      toast.error(describeError(err).title);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open onClose={onClose} size="lg" title={`Minh chứng — tiêu chí ${criterion.code}`}>
      <div className="flex flex-col gap-4">
        <p className="text-sm text-subink">{criterion.title}</p>
        {canEdit && (
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="flex-1">
              <FileDrop file={file} onSelect={setFile} accept={ACCEPT} />
            </div>
            <Button
              onClick={() =>
                file &&
                run(async () => {
                  await api.uploadEvidence(form.id, criterion.id, file);
                  setFile(null);
                }, 'Đã tải minh chứng lên')
              }
              loading={busy}
              disabled={!file}
            >
              Tải lên
            </Button>
          </div>
        )}
        {loading && !data ? (
          <LoadingState />
        ) : (data ?? []).length === 0 ? (
          <EmptyState title="Chưa có minh chứng" description={canEdit ? 'PDF, ảnh, Word hoặc Excel.' : undefined} />
        ) : (
          <ul className="divide-y divide-hairline rounded-lg border border-hairline">
            {(data ?? []).map((ev) => (
              <li key={ev.id} className="flex items-center gap-3 px-3 py-2 text-sm">
                <FileText size={16} className="shrink-0 text-subink" />
                <button
                  type="button"
                  onClick={() => api.openEvidence(ev.id).catch((e) => toast.error(describeError(e).title))}
                  className="min-w-0 flex-1 truncate text-left font-medium text-blueberry hover:underline"
                >
                  {ev.file_name}
                </button>
                <span className="hidden text-xs text-subink sm:inline">{formatDateTime(ev.uploaded_at)}</span>
                {canEdit && (
                  <button
                    type="button"
                    aria-label={`Xoá ${ev.file_name}`}
                    onClick={() => run(() => api.deleteEvidence(form.id, ev.id), 'Đã xoá')}
                    className="text-subink hover:text-overdue"
                  >
                    <Trash2 size={15} />
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Modal>
  );
}
