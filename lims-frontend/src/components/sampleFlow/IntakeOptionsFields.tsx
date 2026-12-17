/**
 * Khối "yêu cầu của khách hàng" trên BM 7.1.01 — đủ các ô tick của phiếu giấy, theo
 * đúng thứ tự trên phiếu để nhân viên chép từ tờ giấy sang không phải dò.
 */
import type { ReactNode } from 'react';
import { Field, Input, Textarea } from '@/components/ui/Field';
import {
  METHOD_BY_LABELS, RESULT_LANGUAGE_LABELS, RETURN_METHOD_LABELS,
  type IntakeFormOptions, type MethodBy, type ResultLanguage, type ReturnMethod,
} from '@/types/intakeForm';

export interface OptionsState {
  options: IntakeFormOptions;
  fax: string;
  other_request: string;
  invoice_info: string;
  mail_address: string;
  recipient_info: string;
}

function Tick({ on, onChange, children }: { on: boolean; onChange: (v: boolean) => void; children: ReactNode }) {
  return (
    <label className="inline-flex cursor-pointer items-center gap-2 rounded-md px-1.5 py-1 text-sm text-ink hover:bg-plate">
      <input type="checkbox" className="h-4 w-4 accent-blueberry" checked={on} onChange={(e) => onChange(e.target.checked)} />
      {children}
    </label>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1 border-b border-hairline py-2 last:border-0 sm:flex-row sm:items-center sm:gap-3">
      <span className="text-sm text-subink sm:w-56 sm:shrink-0">{label}</span>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">{children}</div>
    </div>
  );
}

function toggle<T>(list: T[] | undefined, v: T, on: boolean): T[] {
  const cur = list ?? [];
  return on ? (cur.includes(v) ? cur : [...cur, v]) : cur.filter((x) => x !== v);
}

export function IntakeOptionsFields({
  value, onChange, customerAddress, customerEmail,
}: {
  value: OptionsState;
  onChange: (next: OptionsState) => void;
  customerAddress: string;
  customerEmail: string;
}) {
  const o = value.options;
  const setOpt = (patch: Partial<IntakeFormOptions>) => onChange({ ...value, options: { ...o, ...patch } });
  const setText = (k: Exclude<keyof OptionsState, 'options'>) => (e: { target: { value: string } }) =>
    onChange({ ...value, [k]: e.target.value });

  return (
    <div className="flex flex-col gap-3">
      <div className="rounded-lg border border-hairline px-3">
        <Row label="Phương pháp thử nghiệm của:">
          {(Object.keys(METHOD_BY_LABELS) as MethodBy[]).map((k) => (
            <Tick key={k} on={!!o.method_by?.includes(k)} onChange={(on) => setOpt({ method_by: toggle(o.method_by, k, on) })}>
              {METHOD_BY_LABELS[k]}
            </Tick>
          ))}
          {o.method_by?.includes('other') && (
            <Input
              className="w-full sm:w-56"
              placeholder="Ghi rõ phương pháp khác"
              value={o.method_other ?? ''}
              onChange={(e) => setOpt({ method_other: e.target.value })}
            />
          )}
        </Row>
        <Row label="Sử dụng nhà thầu phụ:">
          <Tick on={o.subcontract === 'required'} onChange={(on) => setOpt({ subcontract: on ? 'required' : null })}>
            Yêu cầu
          </Tick>
          <Tick on={o.subcontract === 'not_required'} onChange={(on) => setOpt({ subcontract: on ? 'not_required' : null })}>
            Không yêu cầu
          </Tick>
        </Row>
        <Row label="Phiếu kết quả thử nghiệm:">
          {(Object.keys(RESULT_LANGUAGE_LABELS) as ResultLanguage[]).map((k) => (
            <Tick
              key={k}
              on={!!o.result_languages?.includes(k)}
              onChange={(on) => setOpt({ result_languages: toggle(o.result_languages, k, on) })}
            >
              {RESULT_LANGUAGE_LABELS[k]}
            </Tick>
          ))}
          <Tick on={!!o.result_fax} onChange={(on) => setOpt({ result_fax: on })}>Fax</Tick>
          {o.result_fax && (
            <Input className="w-full sm:w-44" placeholder="Số fax" value={value.fax} onChange={setText('fax')} />
          )}
        </Row>
        <Row label="Trả kết quả thử nghiệm:">
          {(Object.keys(RETURN_METHOD_LABELS) as ReturnMethod[]).map((k) => (
            <Tick
              key={k}
              on={!!o.return_methods?.includes(k)}
              onChange={(on) => setOpt({ return_methods: toggle(o.return_methods, k, on) })}
            >
              {RETURN_METHOD_LABELS[k]}
              {k === 'email' && o.return_methods?.includes('email') && customerEmail && (
                <span className="text-xs text-subink">({customerEmail})</span>
              )}
            </Tick>
          ))}
        </Row>
        <Row label="Yêu cầu của khách hàng:">
          <Tick on={!!o.return_sample} onChange={(on) => setOpt({ return_sample: on })}>
            Nhận lại mẫu sau khi thử nghiệm
          </Tick>
        </Row>
      </div>

      <Field label="Những yêu cầu khác (nếu có)">
        <Textarea rows={2} value={value.other_request} onChange={setText('other_request')} />
      </Field>
      <Field label="Thông tin xuất hóa đơn" hint="Tên đơn vị, MST, địa chỉ ghi trên hóa đơn — để trống nếu giống thông tin khách hàng.">
        <Textarea rows={2} value={value.invoice_info} onChange={setText('invoice_info')} />
      </Field>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <Field label="Địa chỉ gửi thư">
          <div className="flex gap-2">
            <Input value={value.mail_address} onChange={setText('mail_address')} />
            {customerAddress && value.mail_address !== customerAddress && (
              <button
                type="button"
                className="shrink-0 text-xs text-blueberry hover:underline"
                onClick={() => onChange({ ...value, mail_address: customerAddress })}
              >
                Như địa chỉ KH
              </button>
            )}
          </div>
        </Field>
        <Field label="Tên / Số điện thoại người nhận">
          <Input value={value.recipient_info} onChange={setText('recipient_info')} placeholder="VD: Chị Hà — 0916 947 234" />
        </Field>
      </div>
    </div>
  );
}
