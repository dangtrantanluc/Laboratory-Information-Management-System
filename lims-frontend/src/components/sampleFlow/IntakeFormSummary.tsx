/**
 * Phần nội dung phiếu BM 7.1.01 trong màn chi tiết (m56): mẫu, bảng mẫu, yêu cầu của
 * khách, lệ phí. Tách khỏi SampleFlow.tsx (đã vượt trần kích thước).
 */
import type { ReactNode } from 'react';
import { formatMoney } from '@/lib/format';
import type { SampleIntake } from '@/types';
import {
  METHOD_BY_LABELS, RESULT_LANGUAGE_LABELS, RETURN_METHOD_LABELS,
} from '@/types/intakeForm';

function Item({ label, children, wide }: { label: string; children: ReactNode; wide?: boolean }) {
  return (
    <div className={wide ? 'sm:col-span-2' : undefined}>
      <span className="text-subink">{label}:</span> {children || '—'}
    </div>
  );
}

/** Các ô đã tick, đọc thành câu — để trống thì không hiện dòng đó. */
function optionLines(it: SampleIntake): [string, string][] {
  const o = it.form_options ?? {};
  const out: [string, string][] = [];
  const method = (o.method_by ?? []).map((k) =>
    k === 'other' && o.method_other ? `Khác (${o.method_other})` : METHOD_BY_LABELS[k],
  );
  if (method.length) out.push(['Phương pháp thử nghiệm của', method.join(', ')]);
  if (o.subcontract) out.push(['Sử dụng nhà thầu phụ', o.subcontract === 'required' ? 'Yêu cầu' : 'Không yêu cầu']);
  const langs = (o.result_languages ?? []).map((k) => RESULT_LANGUAGE_LABELS[k]);
  if (o.result_fax) langs.push(`Fax${it.fax ? `: ${it.fax}` : ''}`);
  if (langs.length) out.push(['Phiếu kết quả', langs.join(', ')]);
  const rets = (o.return_methods ?? []).map((k) => RETURN_METHOD_LABELS[k]);
  if (rets.length) out.push(['Trả kết quả', rets.join(', ')]);
  if (o.return_sample) out.push(['Yêu cầu của khách hàng', 'Nhận lại mẫu sau khi thử nghiệm']);
  return out;
}

export function IntakeFormSummary({ intake: it }: { intake: SampleIntake }) {
  const lines = it.sample_lines ?? [];
  const opts = optionLines(it);
  return (
    <div className="flex flex-col gap-3 text-sm">
      <div className="grid grid-cols-1 gap-x-4 gap-y-2 sm:grid-cols-2">
        <Item label="Tên mẫu">{it.sample_type ? <span className="font-medium text-ink">{it.sample_type}</span> : null}</Item>
        <Item label="Số lượng mẫu">{it.sample_count ?? null}</Item>
        <Item label="Ngày hẹn trả KQ">{it.due_date}</Item>
        <Item label="Mô tả mẫu">{it.description}</Item>
      </div>

      {lines.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-hairline scrollbar-thin">
          <table className="w-full min-w-[720px] border-collapse text-xs">
            <thead className="bg-plate text-left text-subink">
              <tr>
                <th className="w-8 px-2 py-1.5 text-center">Stt</th>
                <th className="px-2 py-1.5">Tên mẫu</th>
                <th className="w-12 px-2 py-1.5 text-center">SL</th>
                <th className="px-2 py-1.5">Chỉ tiêu kiểm nghiệm</th>
                <th className="px-2 py-1.5">Phương pháp thử</th>
                <th className="px-2 py-1.5">Mô tả mẫu</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline align-top">
              {lines.map((l, i) => (
                <tr key={l.id ?? i}>
                  <td className="px-2 py-1.5 text-center text-subink">{i + 1}</td>
                  <td className="whitespace-pre-line px-2 py-1.5 font-medium text-ink">{l.sample_name}</td>
                  <td className="px-2 py-1.5 text-center">{l.quantity ?? '—'}</td>
                  <td className="whitespace-pre-line px-2 py-1.5 text-ink">{l.tests ?? '—'}</td>
                  <td className="whitespace-pre-line px-2 py-1.5 text-subink">{l.method ?? '—'}</td>
                  <td className="whitespace-pre-line px-2 py-1.5 text-subink">{l.description ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {(opts.length > 0 || it.other_request || it.invoice_info || it.mail_address || it.recipient_info) && (
        <div className="grid grid-cols-1 gap-x-4 gap-y-1.5 rounded-lg border border-hairline p-3 sm:grid-cols-2">
          {opts.map(([k, v]) => <Item key={k} label={k}>{v}</Item>)}
          {it.other_request && <Item label="Yêu cầu khác" wide>{it.other_request}</Item>}
          {it.invoice_info && <Item label="Thông tin xuất hóa đơn" wide>{it.invoice_info}</Item>}
          {it.mail_address && <Item label="Địa chỉ gửi thư">{it.mail_address}</Item>}
          {it.recipient_info && <Item label="Người nhận">{it.recipient_info}</Item>}
        </div>
      )}

      {(it.fee_amount || it.advance_amount || it.fee_note) && (
        <div className="flex flex-wrap gap-x-6 gap-y-1">
          {it.fee_amount && <Item label="Lệ phí">{formatMoney(it.fee_amount)}</Item>}
          {it.advance_amount && <Item label="Ứng trước">{formatMoney(it.advance_amount)}</Item>}
          {it.remaining_amount && <Item label="Còn lại"><b>{formatMoney(it.remaining_amount)}</b></Item>}
          {it.fee_note && <Item label="Ghi chú lệ phí">{it.fee_note}</Item>}
        </div>
      )}
    </div>
  );
}
