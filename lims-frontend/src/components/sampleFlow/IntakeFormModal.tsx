/**
 * Modal phiếu nhận mẫu BM 7.1.01 — dùng cho cả NHẬN MẪU MỚI lẫn SỬA PHIẾU (m56).
 *
 * Đủ các khối của phiếu giấy: khách hàng → bảng mẫu (tên mẫu, SL, chỉ tiêu, phương
 * pháp, mô tả) → các ô tick yêu cầu → lệ phí. Tách khỏi SampleFlow.tsx vì file đó đã
 * chạm trần kích thước (scripts/check-file-size.mjs — trần chỉ được HẠ).
 */
import { useEffect, useMemo, useState } from 'react';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { Field, Input, Select, Textarea } from '@/components/ui/Field';
import { FormBody, FormSection } from '@/components/ui/FormSection';
import { CustomerPicker } from '@/components/ui/CustomerPicker';
import { useToast } from '@/context/ToastContext';
import { useAuth } from '@/context/AuthContext';
import { describeError } from '@/lib/errors';
import { formatMoney } from '@/lib/format';
import { canManageCustomers } from '@/lib/rbac';
import type { Customer, CustomerContact, SampleIntake } from '@/types';
import type { IntakeFormOptions } from '@/types/intakeForm';
import * as flowApi from '@/api/sampleFlow';
import * as customersApi from '@/api/customers';
import { IntakeOptionsFields, type OptionsState } from './IntakeOptionsFields';
import { IntakeSampleLinesEditor, emptyLine, fromDrafts, toDraft, type LineDraft } from './IntakeSampleLinesEditor';

/** Mã phiếu chỉ đổi được trước khi chuyển lab — lúc đó mã đã dán lên mẫu (backend khoá). */
const CODE_EDITABLE = ['received', 'quoted', 'quote_accepted', 'paid'];

/** Phiếu cũ trước m56 chỉ có 2 ô chọn đơn — dựng lại ô tick từ đó khi mở sửa. */
function initialOptions(it?: SampleIntake): IntakeFormOptions {
  const o = it?.form_options ?? {};
  if (Object.keys(o).length) return o;
  return {
    result_languages: it?.result_language === 'vi' || it?.result_language === 'en' ? [it.result_language] : [],
    return_methods:
      it?.return_method === 'direct' || it?.return_method === 'mail' || it?.return_method === 'email'
        ? [it.return_method]
        : [],
  };
}

const digits = (s: string) => s.replace(/[^\d]/g, '');

export function IntakeFormModal({
  intake, onClose, onDone,
}: {
  /** Có = sửa phiếu này; không có = nhận mẫu mới. */
  intake?: SampleIntake;
  onClose: () => void;
  onDone: (intake: SampleIntake) => void;
}) {
  const toast = useToast();
  const { user } = useAuth();
  const editing = !!intake;
  const [f, setF] = useState({
    // Mã số mẫu do nhân viên tự đặt — KHÔNG sinh sẵn, vì mã phải khớp nhãn đã
    // dán lên mẫu/sổ tay tại quầy nhận, không phải số thứ tự của hệ thống.
    code: intake?.code ?? '',
    customer_name: intake?.customer_name ?? '',
    address: intake?.address ?? '',
    tax_code: intake?.tax_code ?? '',
    contact_person: intake?.contact_person ?? '',
    phone: intake?.phone ?? '',
    email: intake?.email ?? '',
    due_date: intake?.due_date ?? '',
    sample_type: intake?.sample_type ?? '',
    description: intake?.description ?? '',
    fee_amount: intake?.fee_amount ?? '',
    advance_amount: intake?.advance_amount ?? '',
    // m42 — việc đầu tiên nhân viên làm với mẫu vật lý: đếm và xem tình trạng.
    sample_count: intake?.sample_count ? String(intake.sample_count) : '',
    condition_status: intake?.condition_status ?? '',
    condition_note: intake?.condition_note ?? '',
  });
  const [lines, setLines] = useState<LineDraft[]>(
    intake?.sample_lines?.length ? intake.sample_lines.map(toDraft) : [emptyLine()],
  );
  const [opts, setOpts] = useState<OptionsState>({
    options: initialOptions(intake),
    fax: intake?.fax ?? '',
    other_request: intake?.other_request ?? '',
    invoice_info: intake?.invoice_info ?? '',
    mail_address: intake?.mail_address ?? '',
    recipient_info: intake?.recipient_info ?? '',
  });
  // m33 — khách trong sổ; null = vãng lai. Các ô trên là BẢN CHỤP của phiếu, sửa
  // đè không ghi ngược vào sổ (phiếu đã in phải giữ nguyên thông tin lúc nhận mẫu).
  const [customerId, setCustomerId] = useState<string | null>(intake?.customer_id ?? null);
  // m35 — danh bạ của khách đã chọn. CHỈ người còn hiệu lực.
  const [contacts, setContacts] = useState<CustomerContact[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [savingCustomer, setSavingCustomer] = useState(false);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((p) => ({ ...p, [k]: e.target.value }));

  const remaining = useMemo(() => {
    const fee = digits(String(f.fee_amount));
    if (!fee) return null;
    return String(Number(fee) - Number(digits(String(f.advance_amount)) || 0));
  }, [f.fee_amount, f.advance_amount]);
  const lineTotal = fromDrafts(lines).reduce((n, l) => n + (l.quantity ?? 1), 0);

  /** Chọn khách trong sổ → tự điền 6 ô của BM 7.1.01. */
  function pickCustomer(c: Customer) {
    setCustomerId(c.id);
    setF((p) => ({
      ...p,
      customer_name: c.name,
      address: c.address ?? '',
      tax_code: c.tax_code ?? '',
      contact_person: c.contact_person ?? '',
      phone: c.phone ?? '',
      email: c.email ?? '',
    }));
  }

  function applyContact(c: CustomerContact) {
    setF((p) => ({ ...p, contact_person: c.full_name, phone: c.phone ?? '', email: c.email ?? '' }));
  }

  // Đổi khách → nạp danh bạ. Khách chỉ có 1 người thì điền luôn (phiếu mới), KHÔNG bắt
  // bấm chọn: đa số khách rơi vào trường hợp này. Khi SỬA thì không tự đè người đã ghi.
  useEffect(() => {
    if (!customerId) {
      setContacts([]);
      return;
    }
    let alive = true;
    customersApi
      .listCustomerContacts(customerId, false)
      .then((rows) => {
        if (!alive) return;
        setContacts(rows);
        const primary = rows.find((r) => r.is_primary) ?? (rows.length === 1 ? rows[0] : undefined);
        if (primary && !editing) applyContact(primary);
      })
      // Danh bạ hỏng không được chặn việc nhận mẫu — phiếu vẫn gõ tay được.
      .catch(() => alive && setContacts([]));
    return () => {
      alive = false;
    };
  }, [customerId, editing]);

  async function createCustomerFromForm() {
    if (!f.customer_name.trim()) return;
    setSavingCustomer(true);
    try {
      const c = await customersApi.createCustomer({
        name: f.customer_name.trim(),
        address: f.address || null,
        tax_code: f.tax_code || null,
        contact_person: f.contact_person || null,
        phone: f.phone || null,
        email: f.email || null,
      });
      setCustomerId(c.id);
      toast.success(`Đã thêm “${c.name}” vào sổ khách hàng`);
    } catch (err) {
      toast.error(describeError(err).title);
    } finally {
      setSavingCustomer(false);
    }
  }

  async function submit() {
    if (!f.code.trim()) return toast.error('Nhập mã số mẫu');
    if (!f.customer_name.trim()) return toast.error('Nhập tên khách hàng');
    // Nhận mẫu không đạt vẫn hợp lệ — nhưng phải bảo lưu trách nhiệm bằng mô tả.
    if (f.condition_status === 'not_acceptable' && !f.condition_note.trim()) {
      return toast.error('Mẫu không đạt: mô tả sai lệch (thiếu mẫu, sai bao bì, sai nhiệt độ…)');
    }
    const body = {
      customer_id: customerId,
      customer_name: f.customer_name.trim(),
      address: f.address || null,
      tax_code: f.tax_code || null,
      contact_person: f.contact_person || null,
      phone: f.phone || null,
      email: f.email || null,
      due_date: f.due_date || null,
      sample_type: f.sample_type.trim() || null,
      description: f.description.trim() || null,
      sample_lines: fromDrafts(lines),
      form_options: opts.options,
      fax: opts.options.result_fax ? opts.fax.trim() || null : null,
      other_request: opts.other_request.trim() || null,
      invoice_info: opts.invoice_info.trim() || null,
      mail_address: opts.mail_address.trim() || null,
      recipient_info: opts.recipient_info.trim() || null,
      fee_amount: String(f.fee_amount).trim() || null,
      advance_amount: String(f.advance_amount).trim() || null,
    };
    const condition = {
      sample_count: f.sample_count ? Number(f.sample_count) : null,
      condition_status: f.condition_status || null,
      condition_note: f.condition_note || null,
    };
    setSubmitting(true);
    try {
      let it: SampleIntake;
      if (intake) {
        it = await flowApi.updateIntake(intake.id, {
          ...body,
          ...(f.code.trim() !== intake.code ? { code: f.code.trim() } : {}),
        });
        const condChanged =
          condition.sample_count !== (intake.sample_count ?? null) ||
          condition.condition_status !== (intake.condition_status ?? null) ||
          (condition.condition_note ?? '') !== (intake.condition_note ?? '');
        if (condChanged) it = await flowApi.recordIntakeCondition(intake.id, condition);
        toast.success(`Đã lưu phiếu ${it.code}`);
      } else {
        it = await flowApi.createIntake({ code: f.code.trim(), ...body, ...condition });
        if (file) await flowApi.uploadIntakeFile('sample_intake', it.id, file);
        toast.success(`Đã tạo phiếu ${it.code} — phân chỉ tiêu để chuyển lab`);
      }
      onDone(it);
    } catch (err) {
      const e = describeError(err);
      toast.error(e.title, e.description);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open onClose={onClose} size="xl"
      title={editing ? `Sửa phiếu nhận mẫu ${intake.code}` : 'Nhận mẫu mới (BM 7.1.01)'}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>Hủy</Button>
          <Button onClick={submit} loading={submitting}>{editing ? 'Lưu thay đổi' : 'Lưu phiếu'}</Button>
        </>
      }
    >
      <FormBody>
        <FormSection title="Mã phiếu" cols={1}>
          <Field
            label="Mã số mẫu"
            required
            hint={
              editing && !CODE_EDITABLE.includes(intake.status)
                ? 'Phiếu đã chuyển lab — mã đã dán lên mẫu nên không đổi được.'
                : 'Nhân viên tự đặt theo sổ nhận mẫu — trùng mã đã có sẽ bị từ chối.'
            }
          >
            <Input
              autoFocus={!editing}
              value={f.code}
              onChange={set('code')}
              maxLength={32}
              placeholder="VD: 26N001"
              disabled={editing && !CODE_EDITABLE.includes(intake.status)}
            />
          </Field>
        </FormSection>

        <FormSection title="Khách hàng" cols={1}>
          <Field
            label="Tên khách hàng / đơn vị"
            required
            hint="Chọn khách có sẵn trong sổ để tự điền địa chỉ, MST, người liên hệ, ĐT, mail."
          >
            <CustomerPicker
              name={f.customer_name}
              customerId={customerId}
              onNameChange={(v) => {
                // Gõ tay ⇒ không còn là khách đã chọn nữa.
                setCustomerId(null);
                setF((p) => ({ ...p, customer_name: v }));
              }}
              onPick={pickCustomer}
              // canManageIntake rộng hơn canManageCustomers (lab_manager sẽ dính 403).
              onCreateNew={canManageCustomers(user) && !savingCustomer ? createCustomerFromForm : undefined}
            />
          </Field>
          <Field label="Địa chỉ">
            <Input value={f.address} onChange={set('address')} />
          </Field>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
            <Field label="Mã số thuế"><Input value={f.tax_code} onChange={set('tax_code')} /></Field>
            <Field label="Người liên hệ"><Input value={f.contact_person} onChange={set('contact_person')} /></Field>
            <Field label="Điện thoại"><Input value={f.phone} onChange={set('phone')} /></Field>
          </div>
          <Field label="Mail"><Input value={f.email} onChange={set('email')} /></Field>
          {/* Chỉ hiện khi khách có nhiều hơn 1 người liên hệ. */}
          {contacts.length > 1 && (
            <Field label="Chọn người liên hệ" hint="Điền nhanh 3 ô trên từ danh bạ của khách. Vẫn sửa tay được.">
              <Select
                value={contacts.find((c) => c.full_name === f.contact_person)?.id ?? ''}
                onChange={(e) => {
                  const picked = contacts.find((c) => c.id === e.target.value);
                  if (picked) applyContact(picked);
                }}
              >
                <option value="">— Gõ tay —</option>
                {contacts.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.full_name}
                    {c.job_title ? ` · ${c.job_title}` : ''}
                    {c.is_primary ? ' (mặc định)' : ''}
                  </option>
                ))}
              </Select>
            </Field>
          )}
        </FormSection>

        <FormSection
          title="Mẫu thử nghiệm"
          cols={1}
          hint="Tên mẫu = mẫu là gì (ghi vào sổ nhận mẫu). Mô tả mẫu = tình trạng mẫu khi nhận (bao bì, bảo quản, rắn/lỏng, màu…)."
        >
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <Field label="Tên mẫu (loại mẫu)" hint="VD: Hạt giống, Mẫu đất, Mẫu nước">
              <Input value={f.sample_type} onChange={set('sample_type')} />
            </Field>
            <Field
              label="Số lượng mẫu nhận"
              hint={lineTotal > 0 && !f.sample_count ? `Bảng mẫu đang có ${lineTotal} mẫu` : 'Đếm tại quầy, trước khi ký nhận.'}
            >
              <Input type="number" min={1} value={f.sample_count} onChange={set('sample_count')} />
            </Field>
            <Field label="Ngày hẹn trả kết quả" hint="Điền để hệ thống tính được mẫu quá hạn.">
              <Input value={f.due_date} onChange={set('due_date')} placeholder="dd/mm/yyyy" />
            </Field>
          </div>
          <Field label="Bảng mẫu (như trên phiếu)">
            <IntakeSampleLinesEditor lines={lines} onChange={setLines} />
          </Field>
          <Field label="Mô tả mẫu chung" hint="Ghi chung cho cả phiếu nếu các mẫu cùng tình trạng.">
            <Textarea rows={2} value={f.description} onChange={set('description')} />
          </Field>
          <Field label="Tình trạng mẫu">
            <Select value={f.condition_status} onChange={set('condition_status')}>
              <option value="">— Chưa đánh giá —</option>
              <option value="acceptable">Đạt điều kiện tiếp nhận</option>
              <option value="not_acceptable">KHÔNG đạt — nhận có bảo lưu</option>
            </Select>
          </Field>
          {f.condition_status === 'not_acceptable' && (
            <Field
              label="Mô tả sai lệch"
              required
              hint="Thiếu mẫu · sai bao bì · mẫu hỏng · sai nhiệt độ bảo quản. Ghi rõ để bảo lưu trách nhiệm."
            >
              <Textarea rows={2} value={f.condition_note} onChange={set('condition_note')} />
            </Field>
          )}
        </FormSection>

        <FormSection title="Yêu cầu của khách hàng" cols={1}>
          <IntakeOptionsFields value={opts} onChange={setOpts} customerAddress={f.address} customerEmail={f.email} />
        </FormSection>

        <FormSection title="Lệ phí" cols={1}>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <Field label="Lệ phí (VNĐ)"><Input inputMode="numeric" value={f.fee_amount} onChange={set('fee_amount')} placeholder="2.160.000" /></Field>
            <Field label="Ứng trước (VNĐ)"><Input inputMode="numeric" value={f.advance_amount} onChange={set('advance_amount')} /></Field>
            <Field label="Còn lại">
              <div className="flex h-10 items-center rounded-lg bg-plate px-3 text-sm font-medium text-ink">
                {remaining === null ? '—' : formatMoney(remaining)}
              </div>
            </Field>
          </div>
          {intake?.fee_note && <p className="text-xs text-subink">Ghi chú lệ phí cũ: {intake.fee_note}</p>}
        </FormSection>

        {!editing && (
          <FormSection title="Đính kèm" cols={1}>
            <Field label="Phiếu nhận mẫu đã điền (BM 7.1.01)">
              <input type="file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            </Field>
          </FormSection>
        )}
      </FormBody>
    </Modal>
  );
}
