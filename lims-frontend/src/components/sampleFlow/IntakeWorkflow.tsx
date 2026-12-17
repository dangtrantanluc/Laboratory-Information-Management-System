import { useState } from 'react';
import { Check, CircleDollarSign, AlertTriangle, Undo2, XCircle } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Badge, type BadgeTone } from '@/components/ui/Badge';
import { Modal } from '@/components/ui/Modal';
import { Field, Input, Select, Textarea } from '@/components/ui/Field';
import { useToast } from '@/context/ToastContext';
import { useAuth } from '@/context/AuthContext';
import { canDecideIntake } from '@/lib/rbac';
import { describeError } from '@/lib/errors';
import { formatMoney } from '@/lib/format';
import { cn } from '@/lib/cn';
import {
  INTAKE_FLOW,
  INTAKE_STATUS_LABELS,
  PAYMENT_STATUS_LABELS,
  type IntakeStatus,
  type PaymentStatus,
  type SampleIntake,
} from '@/types';
import * as flowApi from '@/api/sampleFlow';

export const INTAKE_TONE: Record<IntakeStatus, BadgeTone> = {
  received: 'neutral',
  quoted: 'info',
  quote_accepted: 'pending',
  paid: 'success',
  dispatched: 'warning',
  completed: 'success',
  cancelled: 'overdue',
  rejected: 'overdue',
};

const PAYMENT_TONE: Record<PaymentStatus, BadgeTone> = {
  unpaid: 'overdue',
  partial: 'warning',
  paid: 'success',
  waived: 'muted',
};

export function IntakeStatusBadge({ status }: { status: IntakeStatus }) {
  return <Badge tone={INTAKE_TONE[status] ?? 'neutral'}>{INTAKE_STATUS_LABELS[status] ?? status}</Badge>;
}

export function PaymentBadge({ status }: { status?: PaymentStatus }) {
  if (!status) return <span className="text-subink">—</span>;
  return <Badge tone={PAYMENT_TONE[status]} dot>{PAYMENT_STATUS_LABELS[status]}</Badge>;
}

/**
 * Khối theo dõi tiến trình phiếu (m28): thanh 6 bước + nút chuyển bước hợp lệ
 * + ghi nhận thanh toán + CẢNH BÁO khi chuyển lab mà khách chưa thanh toán.
 */
export function IntakeWorkflow({
  intake,
  canManage,
  onChanged,
}: {
  intake: SampleIntake;
  canManage: boolean;
  onChanged: () => void;
}) {
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const [payOpen, setPayOpen] = useState(false);
  // m42 — từ chối tiếp nhận là QUYẾT ĐỊNH KỸ THUẬT, bắt buộc lý do. Backend chặn
  // (400) nếu thiếu; modal ở đây để người dùng không phải gặp lỗi mới biết.
  const [rejectOpen, setRejectOpen] = useState(false);
  // m56 — lùi bước để sửa phiếu (kể cả đã trả kết quả / đã huỷ). Bắt buộc lý do.
  const [revertOpen, setRevertOpen] = useState(false);
  const { user } = useAuth();
  const prev = intake.previous_status as IntakeStatus | null | undefined;
  const canRevert = canManage && canDecideIntake(user) && !!prev;

  const status = intake.status;
  const flowIdx = INTAKE_FLOW.indexOf(status);
  const cancelled = status === 'cancelled' || status === 'rejected';
  const closed = cancelled || status === 'completed';
  const unpaid = intake.payment_status === 'unpaid' || intake.payment_status === 'partial';
  // Cảnh báo (không chặn): chuyển lab khi khách chưa thanh toán đủ
  const showPayWarning = unpaid && ['received', 'quoted', 'quote_accepted'].includes(status);

  async function go(next: IntakeStatus) {
    setBusy(next);
    try {
      await flowApi.changeIntakeStatus(intake.id, next);
      toast.success(`Đã chuyển sang "${INTAKE_STATUS_LABELS[next]}"`);
      onChanged();
    } catch (err) {
      const e = describeError(err);
      toast.error(e.title, e.description);
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="rounded-xl border border-hairline bg-plate p-4">
      {/* Thanh tiến trình 6 bước */}
      <div className="flex flex-wrap items-center gap-y-2">
        {INTAKE_FLOW.map((s, i) => {
          const done = !cancelled && flowIdx >= i;
          const current = !cancelled && flowIdx === i;
          return (
            <div key={s} className="flex items-center">
              <div className="flex items-center gap-1.5">
                <span
                  className={cn(
                    'flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-bold',
                    done ? 'bg-blueberry text-white' : 'bg-hairline text-stem',
                    current && 'ring-2 ring-blueberry/30',
                  )}
                >
                  {done ? <Check size={12} /> : i + 1}
                </span>
                <span className={cn('text-xs', current ? 'font-semibold text-ink' : 'text-subink')}>
                  {INTAKE_STATUS_LABELS[s]}
                </span>
              </div>
              {i < INTAKE_FLOW.length - 1 && (
                <span className={cn('mx-2 h-px w-5', done ? 'bg-blueberry' : 'bg-hairline')} />
              )}
            </div>
          );
        })}
        {cancelled && (
          <Badge tone="overdue" className="ml-2">
            <XCircle size={12} /> {INTAKE_STATUS_LABELS[status]}
          </Badge>
        )}
      </div>

      {/* m42 — quyết định từ chối: ai, lúc nào, vì sao. Hiển thị ngay, không giấu
          trong ghi chú, vì đây là thứ phải giải trình khi đánh giá hồ sơ. */}
      {status === 'rejected' && intake.rejected_reason && (
        <div className="mt-3 rounded-lg border border-overdue/40 bg-overdue/10 p-2.5 text-sm text-ink">
          <strong>Từ chối tiếp nhận:</strong> {intake.rejected_reason}
          {intake.decided_by_name ? ` — ${intake.decided_by_name}` : ''}
        </div>
      )}
      {intake.condition_status === 'not_acceptable' && (
        <div className="mt-3 rounded-lg border border-warning/40 bg-warning/10 p-2.5 text-sm text-ink">
          <strong>Mẫu không đạt điều kiện tiếp nhận (đã nhận có bảo lưu):</strong>{' '}
          {intake.condition_note}
        </div>
      )}

      {/* Thanh toán */}
      <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-hairline pt-3 text-sm">
        <span className="flex items-center gap-1.5 text-subink">
          <CircleDollarSign size={14} /> Thanh toán:
        </span>
        <PaymentBadge status={intake.payment_status} />
        {intake.paid_amount && <span className="font-medium text-ink">{formatMoney(intake.paid_amount)}</span>}
        {intake.payment_ref && <span className="text-xs text-subink">Mã CK: {intake.payment_ref}</span>}
        {canManage && (
          <Button size="sm" variant="secondary" onClick={() => setPayOpen(true)}>
            Ghi nhận thanh toán
          </Button>
        )}
      </div>

      {/* Cảnh báo chưa thanh toán (không chặn) */}
      {showPayWarning && (
        <div className="mt-3 flex items-start gap-2 rounded-lg border border-warning/40 bg-warning/10 p-2.5 text-xs text-ink">
          <AlertTriangle size={14} className="mt-0.5 shrink-0 text-warning" />
          <span>
            Khách hàng <strong>chưa thanh toán đủ</strong>. Nên báo giá và nhận thanh toán trước khi chuyển
            mẫu cho phòng lab (vẫn có thể chuyển nếu cần).
          </span>
        </div>
      )}

      {/* Nút chuyển bước */}
      {canManage && (intake.next_statuses?.length ?? 0) > 0 && (
        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-hairline pt-3">
          <span className="text-xs text-subink">Chuyển bước:</span>
          {intake.next_statuses!.map((s) => (
            <Button
              key={s}
              size="sm"
              variant={s === 'cancelled' || s === 'rejected' ? 'secondary' : 'primary'}
              loading={busy === s}
              onClick={() => (s === 'rejected' ? setRejectOpen(true) : go(s))}
            >
              {INTAKE_STATUS_LABELS[s]}
            </Button>
          ))}
        </div>
      )}

      {canRevert && (
        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-hairline pt-3">
          {closed && (
            <span className="text-xs text-subink">Phiếu đã đóng nên các trường bị khoá — muốn sửa, quay lại bước trước.</span>
          )}
          <Button size="sm" variant="secondary" className="ml-auto" onClick={() => setRevertOpen(true)}>
            <Undo2 size={14} /> Quay lại “{INTAKE_STATUS_LABELS[prev!]}”
          </Button>
        </div>
      )}

      {revertOpen && prev && (
        <RevertModal
          intake={intake}
          target={prev}
          onClose={() => setRevertOpen(false)}
          onDone={() => { setRevertOpen(false); onChanged(); }}
        />
      )}
      {rejectOpen && (
        <RejectModal
          intake={intake}
          onClose={() => setRejectOpen(false)}
          onDone={() => { setRejectOpen(false); onChanged(); }}
        />
      )}
      {payOpen && (
        <PaymentModal
          intake={intake}
          onClose={() => setPayOpen(false)}
          onSaved={() => { setPayOpen(false); onChanged(); }}
        />
      )}
    </div>
  );
}

function PaymentModal({
  intake, onClose, onSaved,
}: {
  intake: SampleIntake; onClose: () => void; onSaved: () => void;
}) {
  const toast = useToast();
  const [f, setF] = useState({
    payment_status: (intake.payment_status ?? 'unpaid') as PaymentStatus,
    paid_amount: intake.paid_amount ?? '',
    payment_date: intake.payment_date ?? '',
    payment_ref: intake.payment_ref ?? '',
    payment_note: intake.payment_note ?? '',
  });
  const [saving, setSaving] = useState(false);

  async function save() {
    setSaving(true);
    try {
      await flowApi.updateIntakePayment(intake.id, {
        payment_status: f.payment_status,
        paid_amount: f.paid_amount.toString().trim() || null,
        payment_date: f.payment_date || null,
        payment_ref: f.payment_ref.trim() || null,
        payment_note: f.payment_note.trim() || null,
      });
      toast.success('Đã ghi nhận thanh toán');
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
      title="Ghi nhận thanh toán"
      description={`Phiếu ${intake.code}`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Hủy</Button>
          <Button onClick={save} loading={saving}>Lưu</Button>
        </>
      }
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Field label="Trạng thái thanh toán" required>
          <Select
            value={f.payment_status}
            onChange={(e) => setF((p) => ({ ...p, payment_status: e.target.value as PaymentStatus }))}
          >
            {(Object.keys(PAYMENT_STATUS_LABELS) as PaymentStatus[]).map((s) => (
              <option key={s} value={s}>{PAYMENT_STATUS_LABELS[s]}</option>
            ))}
          </Select>
        </Field>
        <Field label="Số tiền đã nhận (VNĐ)">
          <Input
            value={f.paid_amount}
            onChange={(e) => setF((p) => ({ ...p, paid_amount: e.target.value }))}
            placeholder="224208000"
          />
        </Field>
        <Field label="Ngày thanh toán">
          <Input
            type="date"
            value={f.payment_date ?? ''}
            onChange={(e) => setF((p) => ({ ...p, payment_date: e.target.value }))}
          />
        </Field>
        <Field label="Mã giao dịch / số UNC">
          <Input
            value={f.payment_ref}
            onChange={(e) => setF((p) => ({ ...p, payment_ref: e.target.value }))}
            placeholder="VD: UNC-98765"
          />
        </Field>
        <Field label="Ghi chú" className="md:col-span-2">
          <Textarea
            rows={2}
            value={f.payment_note}
            onChange={(e) => setF((p) => ({ ...p, payment_note: e.target.value }))}
          />
        </Field>
      </div>
    </Modal>
  );
}


/** m42 — từ chối tiếp nhận mẫu. Lý do BẮT BUỘC (backend enforce, đây là lớp UX). */
function RejectModal({
  intake, onClose, onDone,
}: {
  intake: SampleIntake; onClose: () => void; onDone: () => void;
}) {
  const toast = useToast();
  const [reason, setReason] = useState('');
  const [saving, setSaving] = useState(false);

  async function submit() {
    if (!reason.trim()) return toast.error('Nhập lý do từ chối');
    setSaving(true);
    try {
      await flowApi.changeIntakeStatus(intake.id, 'rejected', reason.trim());
      toast.success('Đã ghi nhận từ chối tiếp nhận');
      onDone();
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
      title="Từ chối tiếp nhận mẫu"
      description={`Phiếu ${intake.code}`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>Hủy</Button>
          <Button onClick={submit} loading={saving}>Xác nhận từ chối</Button>
        </>
      }
    >
      <Field
        label="Lý do từ chối"
        required
        hint="Thiếu mẫu · sai bao bì · mẫu hỏng · sai nhiệt độ bảo quản · thiếu thông tin"
      >
        <Textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} autoFocus />
      </Field>
      <p className="mt-2 text-xs text-subink">
        Nếu khách vẫn muốn làm dù mẫu không đạt, đừng từ chối — ghi{' '}
        <strong>tình trạng mẫu</strong> là “không đạt” kèm mô tả sai lệch, phiếu vẫn chạy tiếp.
      </p>
    </Modal>
  );
}


/** m56 — quay phiếu về bước trước. Lý do bắt buộc: phiếu là hồ sơ, mọi lần lùi phải giải trình được. */
function RevertModal({
  intake, target, onClose, onDone,
}: {
  intake: SampleIntake; target: IntakeStatus; onClose: () => void; onDone: () => void;
}) {
  const toast = useToast();
  const [reason, setReason] = useState('');
  const [saving, setSaving] = useState(false);

  async function submit() {
    if (reason.trim().length < 3) return toast.error('Ghi rõ lý do quay lại');
    setSaving(true);
    try {
      await flowApi.revertIntake(intake.id, reason.trim());
      toast.success(`Đã đưa phiếu về "${INTAKE_STATUS_LABELS[target]}"`, 'Giờ có thể sửa phiếu.');
      onDone();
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
      title="Quay lại bước trước"
      description={`Phiếu ${intake.code}: “${INTAKE_STATUS_LABELS[intake.status]}” → “${INTAKE_STATUS_LABELS[target]}”`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>Hủy</Button>
          <Button onClick={submit} loading={saving}>Quay lại</Button>
        </>
      }
    >
      <Field label="Lý do" required hint="VD: Ghi sai tên mẫu, khách đổi thông tin xuất hoá đơn, huỷ nhầm phiếu…">
        <Textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} autoFocus />
      </Field>
      <p className="mt-2 text-xs text-subink">
        Lý do được ghi vào ghi chú phiếu và nhật ký hệ thống. Phiếu kết quả đã phát hành (nếu có) vẫn giữ nguyên.
      </p>
    </Modal>
  );
}
