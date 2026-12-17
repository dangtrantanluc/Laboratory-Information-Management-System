/** m56 — xuất Sổ nhận mẫu BM 6.4/07/RIBE (PDF A4 ngang) theo khoảng ngày nhận mẫu. */
import { useState } from 'react';
import { FileDown } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { Field, Input } from '@/components/ui/Field';
import { useToast } from '@/context/ToastContext';
import { describeError } from '@/lib/errors';
import * as flowApi from '@/api/sampleFlow';

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

export function IntakeRegisterModal({ onClose }: { onClose: () => void }) {
  const toast = useToast();
  const now = new Date();
  const [from, setFrom] = useState(iso(new Date(now.getFullYear(), 0, 1)));
  const [to, setTo] = useState(iso(now));
  const [withCancelled, setWithCancelled] = useState(false);
  const [busy, setBusy] = useState(false);

  async function download() {
    if (from && to && from > to) return toast.error('Từ ngày phải trước đến ngày');
    setBusy(true);
    try {
      await flowApi.downloadIntakeRegister({ date_from: from || undefined, date_to: to || undefined, include_cancelled: withCancelled });
      onClose();
    } catch (err) {
      const e = describeError(err);
      toast.error(e.title, e.description);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title="Xuất Sổ nhận mẫu (BM 6.4/07)"
      description="PDF khổ A4 ngang: mỗi phiếu một dòng, bên dưới là từng mẫu và chỉ tiêu."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>Hủy</Button>
          <Button onClick={download} loading={busy}><FileDown size={15} /> Tải PDF</Button>
        </>
      }
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Field label="Nhận mẫu từ ngày"><Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
        <Field label="Đến ngày"><Input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
      </div>
      <label className="mt-3 flex items-center gap-2 text-sm text-ink">
        <input type="checkbox" className="h-4 w-4 accent-blueberry" checked={withCancelled} onChange={(e) => setWithCancelled(e.target.checked)} />
        Gồm cả phiếu đã huỷ
      </label>
      <p className="mt-2 text-xs text-subink">
        Cột "Ngày trả" lấy ngày phát hành/gửi phiếu kết quả; "Ngày hẹn" là ngày hẹn trả ghi trên phiếu nhận.
      </p>
    </Modal>
  );
}
