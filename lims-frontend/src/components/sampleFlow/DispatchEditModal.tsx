/**
 * Chi tiết + sửa một dòng chỉ tiêu của phiếu chuyển (BM 7.1.02). Tách khỏi
 * SampleFlow.tsx (m56) để file trang về dưới trần kích thước.
 */
import { useState } from 'react';
import { Download } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { Field, Input, Select, Textarea } from '@/components/ui/Field';
import { useToast } from '@/context/ToastContext';
import { useAuth } from '@/context/AuthContext';
import { describeError } from '@/lib/errors';
import { formatDateTime, formatMoney } from '@/lib/format';
import { canEnterDispatchResult, canUpdateDispatch } from '@/lib/rbac';
import { DISPATCH_STATUS_LABELS, type DispatchStatus, type SampleDispatch } from '@/types';
import * as flowApi from '@/api/sampleFlow';

export function DispatchEditModal({
  dispatch, canEdit, onClose, onSaved,
}: {
  dispatch: SampleDispatch; canEdit: boolean; onClose: () => void; onSaved: () => void;
}) {
  const toast = useToast();
  const { user } = useAuth();
  const canAdmin = canUpdateDispatch(user);
  const canResult = canEnterDispatchResult(user);
  const [f, setF] = useState({
    sample_name: dispatch.sample_name ?? '',
    quantity: String(dispatch.quantity ?? 1),
    don_vi: dispatch.don_vi ?? '',
    phuong_phap: dispatch.phuong_phap ?? '',
    ket_qua: dispatch.ket_qua ?? '',
    note: dispatch.note ?? '',
    status: dispatch.status,
  });
  const [saving, setSaving] = useState(false);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) =>
    setF((p) => ({ ...p, [k]: e.target.value }));

  async function save() {
    setSaving(true);
    try {
      // m37 — hai nhóm field đi hai endpoint theo hai quyền; saveDispatchEdit
      // định tuyến và bỏ qua nhóm mà người dùng không có quyền ghi.
      await flowApi.saveDispatchEdit(dispatch.id, {
        sample_name: f.sample_name.trim() || null,
        quantity: Number(f.quantity) || 1,
        note: f.note.trim() || null,
        don_vi: f.don_vi.trim() || null,
        phuong_phap: f.phuong_phap.trim() || null,
        ket_qua: f.ket_qua.trim() || null,
        status: f.status as DispatchStatus,
      }, { admin: canAdmin, result: canResult });
      toast.success('Đã cập nhật chỉ tiêu');
      onSaved();
    } catch (err) {
      const e = describeError(err);
      toast.error(e.title, e.description);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={dispatch.chi_tieu}
      description={`Phiếu ${dispatch.intake_code ?? ''} · ${dispatch.target_department_name ?? ''}`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Đóng</Button>
          {canEdit && <Button onClick={save} loading={saving}>Lưu thay đổi</Button>}
        </>
      }
    >
      <div className="flex flex-col gap-4">
        {/* Thông tin không sửa được */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1.5 rounded-lg bg-plate p-3 text-sm">
          <div><span className="text-subink">Chỉ tiêu:</span> <span className="font-medium text-ink">{dispatch.chi_tieu}</span></div>
          <div><span className="text-subink">Phòng lab:</span> {dispatch.target_department_name ?? '—'}</div>
          <div>
            <span className="text-subink">Từ danh mục:</span>{' '}
            {dispatch.test_parameter_id ? <Badge tone="success">Có</Badge> : <Badge tone="muted">Nhập tự do</Badge>}
          </div>
          <div>
            <span className="text-subink">Đơn giá:</span>{' '}
            {dispatch.unit_price ? formatMoney(dispatch.unit_price) : '—'}
          </div>
          <div><span className="text-subink">Chuyển lúc:</span> {dispatch.dispatched_at ? formatDateTime(dispatch.dispatched_at) : '—'}</div>
          <div><span className="text-subink">Hoàn thành:</span> {dispatch.completed_at ? formatDateTime(dispatch.completed_at) : '—'}</div>
        </div>

        {/* Các cột BM 7.1.02. m37 — hai nhóm quyền khác nhau trong cùng một form:
            hành chính (Phòng nhận mẫu) và kết quả (người thực hiện phép thử). */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Field label="Loại / Tên mẫu" className="md:col-span-2">
            <Input value={f.sample_name} onChange={set('sample_name')} disabled={!canAdmin} />
          </Field>
          <Field label="Số lượng">
            <Input type="number" min={1} value={f.quantity} onChange={set('quantity')} disabled={!canAdmin} />
          </Field>
          <Field label="Đơn vị">
            <Input value={f.don_vi} onChange={set('don_vi')} disabled={!canResult} placeholder="mg/L, CFU/g…" />
          </Field>
          <Field label="Phương pháp thử nghiệm" className="md:col-span-2">
            <Input value={f.phuong_phap} onChange={set('phuong_phap')} disabled={!canResult} />
          </Field>
          <Field label="Kết quả">
            <Input value={f.ket_qua} onChange={set('ket_qua')} disabled={!canResult} />
          </Field>
          {/* Chỉ hiển thị: danh tính người thực hiện do backend ghi từ tài khoản. */}
          <Field label="Cán bộ phân tích">
            <Input value={dispatch.performed_by_name ?? dispatch.can_bo ?? ''} readOnly disabled />
          </Field>
          <Field label="Trạng thái">
            <Select value={f.status} onChange={set('status')} disabled={!canResult}>
              {[dispatch.status, ...(dispatch.next_statuses ?? [])].map((s) => (
                <option key={s} value={s}>{DISPATCH_STATUS_LABELS[s]}</option>
              ))}
            </Select>
          </Field>
          <Field label="Ghi chú" className="md:col-span-2">
            <Textarea rows={2} value={f.note} onChange={set('note')} disabled={!canAdmin} />
          </Field>
        </div>

        {/* Tệp đính kèm của chỉ tiêu */}
        {dispatch.files.length > 0 && (
          <div>
            <div className="mb-1 text-sm font-semibold text-ink">Tệp đính kèm</div>
            {dispatch.files.map((file) => (
              <button
                key={file.id}
                className="flex items-center gap-1 text-sm text-blueberry hover:underline"
                onClick={() => flowApi.openFile(file.id).catch((e) => toast.error(describeError(e).title))}
              >
                <Download size={13} /> {file.file_name}
              </button>
            ))}
          </div>
        )}
      </div>
    </Modal>
  );
}
