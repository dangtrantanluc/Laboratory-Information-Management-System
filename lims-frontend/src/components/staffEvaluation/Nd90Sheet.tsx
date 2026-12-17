/**
 * Phiếu ĐÁNH GIÁ, XẾP LOẠI CHẤT LƯỢNG VIÊN CHỨC, NGƯỜI LAO ĐỘNG (mẫu NĐ 90/2020) —
 * trình bày như tờ giấy, giống hệ thống của Trường.
 *
 * Phạm vi Viện: mục I–II do viên chức điền; mục IV ở đây là phần VIỆN ĐỀ XUẤT (nhận xét
 * của Hội đồng + mức đề xuất). Kết quả xếp loại chính thức và chữ ký Hiệu trưởng thuộc hệ
 * thống của Trường nên chỉ ghi "do Trường quyết định". Mục III (cấp phó của người đứng
 * đầu đơn vị) cũng thuộc cấp Trường.
 */
import { useRef } from 'react';
import { Printer } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { cn } from '@/lib/cn';
import * as api from '@/api/staffEvaluations';
import type { EvalDraft } from './useEvalDraft';

const SECTION_I: [api.Nd90Key, string][] = [
  ['political', '1. Chính trị tư tưởng:'],
  ['ethics', '2. Đạo đức, lối sống:'],
  ['manner', '3. Tác phong, lề lối làm việc:'],
  ['discipline', '4. Ý thức tổ chức kỷ luật:'],
  [
    'task_result',
    '5. Kết quả thực hiện chức trách, nhiệm vụ được giao (xác định rõ nội dung công việc thực hiện; tỷ lệ hoàn thành, chất lượng, tiến độ công việc):',
  ],
  [
    'service_attitude',
    '6. Thái độ phục vụ nhân dân, doanh nghiệp (đối với những vị trí tiếp xúc trực tiếp hoặc trực tiếp giải quyết công việc của người dân và doanh nghiệp):',
  ],
];
const SECTION_MANAGER: [api.Nd90Key, string][] = [
  ['manager_unit_result', '7. Kết quả hoạt động của cơ quan, tổ chức, đơn vị được giao quản lý, phụ trách:'],
  ['manager_leadership', '8. Năng lực lãnh đạo, quản lý:'],
  ['manager_unity', '9. Năng lực tập hợp, đoàn kết:'],
];
const CLASSES: api.EvalClass[] = ['excellent', 'good', 'pass', 'fail'];

function Lined({
  value,
  editable,
  onChange,
  rows = 2,
}: {
  value: string;
  editable: boolean;
  onChange?: (v: string) => void;
  rows?: number;
}) {
  if (!editable)
    return (
      <div className="min-h-[34px] whitespace-pre-wrap border-b border-dotted border-ink/50 pb-1 pt-1">{value || ' '}</div>
    );
  return (
    <textarea
      value={value}
      rows={rows}
      onChange={(e) => onChange?.(e.target.value)}
      className="w-full resize-y border-0 border-b border-dotted border-ink/50 bg-[#fafdf7] px-1 py-1 font-serif text-[15px] outline-none focus:bg-[#f1f8ec]"
    />
  );
}

function Paper({
  form,
  draft,
  setDraft,
  suggested,
  printMode = false,
}: {
  form: api.EvalForm;
  draft: EvalDraft;
  setDraft: (fn: (d: EvalDraft) => EvalDraft) => void;
  suggested: api.EvalClass | null;
  printMode?: boolean;
}) {
  const editSelf = form.can_edit_self && !printMode;
  const editCouncil = form.can_review && !printMode;
  const set = <K extends keyof EvalDraft>(k: K, v: EvalDraft[K]) => setDraft((d) => ({ ...d, [k]: v }));
  const setNd = (k: api.Nd90Key, v: string) => setDraft((d) => ({ ...d, nd90: { ...d.nd90, [k]: v } }));
  const allowed = CLASSES.filter((c) => suggested && api.CLASS_ORDER[c] <= api.CLASS_ORDER[suggested]);
  const inputCls = 'border-0 border-b border-dotted border-ink/50 bg-[#fafdf7] px-1 font-serif outline-none';

  return (
    <div className="mx-auto max-w-[820px] bg-white px-6 py-8 font-serif text-[15px] leading-relaxed text-ink sm:px-12">
      <div className="grid grid-cols-1 gap-4 text-center text-[14px] font-bold sm:grid-cols-2">
        <div>
          BỘ GIÁO DỤC VÀ ĐÀO TẠO
          <br />
          TRƯỜNG ĐẠI HỌC NÔNG LÂM
          <br />
          <span className="border-b border-ink pb-0.5">THÀNH PHỐ HỒ CHÍ MINH</span>
        </div>
        <div>
          CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
          <br />
          <span className="border-b border-ink pb-0.5">Độc lập - Tự do - Hạnh phúc</span>
        </div>
      </div>
      <h2 className="mt-8 text-center text-[17px] font-bold">
        PHIẾU ĐÁNH GIÁ, XẾP LOẠI CHẤT LƯỢNG VIÊN CHỨC, NGƯỜI LAO ĐỘNG
        <br />
        Năm {form.period.year}
      </h2>

      <div className="mt-6 flex flex-col gap-2">
        <div className="flex flex-wrap items-baseline gap-2">
          <span>Họ và tên:</span>
          <span className="font-medium uppercase">{form.full_name}</span>
          {editSelf ? (
            <>
              (<input
                value={draft.staff_code}
                placeholder="mã viên chức"
                onChange={(e) => set('staff_code', e.target.value)}
                className={cn(inputCls, 'w-28')}
              />)
            </>
          ) : (
            draft.staff_code && <span>({draft.staff_code})</span>
          )}
        </div>
        {(
          [
            ['job_title', 'Chức danh nghề nghiệp:', 'vd: Kỹ sư (hạng III)'],
            ['department_name', 'Đơn vị công tác:', ''],
          ] as const
        ).map(([k, label, ph]) => (
          <div key={k} className="flex items-baseline gap-2">
            <span className="shrink-0">{label}</span>
            {editSelf ? (
              <input value={draft[k]} placeholder={ph} onChange={(e) => set(k, e.target.value)} className={cn(inputCls, 'flex-1')} />
            ) : (
              <span className="flex-1 border-b border-dotted border-ink/50">{draft[k]}</span>
            )}
          </div>
        ))}
        <div className="flex flex-wrap items-baseline gap-2 text-[14px]">
          <span>Thời gian công tác trong năm:</span>
          {editSelf || editCouncil ? (
            <input
              type="number"
              min={0}
              max={12}
              value={draft.months_worked}
              onChange={(e) => set('months_worked', Math.max(0, Math.min(12, Number(e.target.value))))}
              className={cn(inputCls, 'w-14 text-center')}
            />
          ) : (
            <b>{draft.months_worked}</b>
          )}
          <span>tháng</span>
          <label className="ml-3 inline-flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={draft.part_year_excused}
              disabled={!(editSelf || editCouncil)}
              onChange={(e) => set('part_year_excused', e.target.checked)}
            />
            có nghỉ ốm / thai sản theo luật BHXH
          </label>
        </div>
      </div>

      <h3 className="mt-6 font-bold">I. KẾT QUẢ TỰ ĐÁNH GIÁ</h3>
      {SECTION_I.map(([k, label]) => (
        <div key={k} className="mt-3">
          <p>{label}</p>
          <Lined value={draft.nd90[k]} editable={editSelf} onChange={(v) => setNd(k, v)} />
        </div>
      ))}
      {editSelf && (
        <label className="mt-4 inline-flex items-center gap-2 text-[14px]">
          <input type="checkbox" checked={draft.is_manager} onChange={(e) => set('is_manager', e.target.checked)} />
          Tôi là viên chức quản lý (điền thêm mục 7–9)
        </label>
      )}
      {draft.is_manager && (
        <>
          <h3 className="mt-6 font-bold">PHẦN DÀNH RIÊNG CHO VIÊN CHỨC QUẢN LÝ</h3>
          {SECTION_MANAGER.map(([k, label]) => (
            <div key={k} className="mt-3">
              <p>{label}</p>
              <Lined value={draft.nd90[k]} editable={editSelf} onChange={(v) => setNd(k, v)} />
            </div>
          ))}
        </>
      )}

      <h3 className="mt-6 font-bold">II. TỰ NHẬN XÉT, XẾP LOẠI CHẤT LƯỢNG</h3>
      <p className="mt-3">1. Tự nhận xét ưu, khuyết điểm:</p>
      <Lined value={draft.nd90.self_review} editable={editSelf} onChange={(v) => setNd('self_review', v)} rows={3} />
      <div className="mt-3 flex flex-wrap items-baseline gap-2">
        <span>2. Tự xếp loại chất lượng:</span>
        {editSelf ? (
          <select
            value={draft.self_class ?? ''}
            onChange={(e) => set('self_class', (e.target.value || null) as api.EvalClass | null)}
            className="rounded border border-hairline bg-[#fafdf7] px-2 py-1 font-serif"
          >
            <option value="">-- Chọn --</option>
            {CLASSES.map((c) => (
              <option key={c} value={c}>
                {api.CLASS_LABELS[c]}
              </option>
            ))}
          </select>
        ) : (
          <span className="flex-1 border-b border-dotted border-ink/50 font-medium">
            {draft.self_class ? api.CLASS_LABELS[draft.self_class] : ''}
          </span>
        )}
      </div>
      <p className="mt-1 text-center text-[14px] italic">
        (Hoàn thành xuất sắc nhiệm vụ; hoàn thành tốt nhiệm vụ; hoàn thành nhiệm vụ; không hoàn thành nhiệm vụ).
      </p>
      <Signature title="NGƯỜI TỰ NHẬN XÉT" sub="(ký, ghi rõ họ tên)" name={form.full_name} />

      <h3 className="mt-10 font-bold">IV. KẾT QUẢ ĐÁNH GIÁ, XẾP LOẠI CHẤT LƯỢNG VIÊN CHỨC, NGƯỜI LAO ĐỘNG</h3>
      <p className="mt-3">1. Nhận xét ưu, khuyết điểm (Hội đồng đánh giá của đơn vị):</p>
      <Lined
        value={draft.council_comment}
        editable={editCouncil}
        onChange={(v) => set('council_comment', v)}
        rows={3}
      />
      {(editCouncil || draft.discipline) && (
        <div className="mt-3 text-[14px]">
          <label className="inline-flex items-center gap-2">
            <input
              type="checkbox"
              checked={draft.discipline}
              disabled={!editCouncil}
              onChange={(e) => set('discipline', e.target.checked)}
            />
            Bị kỷ luật từ khiển trách trở lên / có kết luận vi phạm trong năm (xếp Không hoàn thành nhiệm vụ)
          </label>
          {draft.discipline && (
            <Lined
              value={draft.discipline_note}
              editable={editCouncil}
              onChange={(v) => set('discipline_note', v)}
            />
          )}
        </div>
      )}
      <div className="mt-4 flex flex-wrap items-center gap-2">
        <span>Đơn vị đề xuất kết quả xếp loại chất lượng:</span>
        {editCouncil ? (
          <select
            value={draft.unit_class ?? ''}
            disabled={!suggested}
            onChange={(e) => set('unit_class', (e.target.value || null) as api.EvalClass | null)}
            className="rounded border border-hairline bg-[#fafdf7] px-2 py-1 font-serif"
          >
            <option value="">-- Chọn --</option>
            {allowed.map((c) => (
              <option key={c} value={c}>
                {api.CLASS_LABELS[c]}
              </option>
            ))}
          </select>
        ) : (
          <span className="font-medium">{draft.unit_class ? api.CLASS_LABELS[draft.unit_class] : '—'}</span>
        )}
        {!printMode && (
          <span className="text-[13px] italic text-subink">
            Gợi ý theo điểm: {suggested ? api.CLASS_LABELS[suggested] : 'không xếp loại'}
          </span>
        )}
      </div>
      {editCouncil && draft.unit_class && suggested && api.CLASS_ORDER[draft.unit_class] < api.CLASS_ORDER[suggested] && (
        <div className="mt-2 text-[14px]">
          <p>Lý do đề xuất thấp hơn mức gợi ý theo điểm (bắt buộc):</p>
          <Lined value={draft.unit_class_reason} editable onChange={(v) => set('unit_class_reason', v)} />
        </div>
      )}
      <p className="mt-3">
        2. Kết quả đánh giá, xếp loại chất lượng: <i className="text-subink">do Trường quyết định trên hệ thống của Trường.</i>
      </p>
      <Signature title="THỦ TRƯỞNG ĐƠN VỊ" sub="(ký, ghi rõ họ tên)" name={form.finalized_by_name ?? ''} />
    </div>
  );
}

function Signature({ title, sub, name }: { title: string; sub: string; name: string }) {
  return (
    <div className="mt-6 flex justify-end">
      <div className="w-72 text-center">
        <p>Ngày.....tháng.....năm.....</p>
        <p className="font-bold">{title}</p>
        <p className="text-[14px] italic">{sub}</p>
        <p className="mt-16 font-bold uppercase">{name}</p>
      </div>
    </div>
  );
}

export function Nd90Sheet(props: {
  form: api.EvalForm;
  draft: EvalDraft;
  setDraft: (fn: (d: EvalDraft) => EvalDraft) => void;
  suggested: api.EvalClass | null;
}) {
  const printRef = useRef<HTMLDivElement>(null);

  function print() {
    const html = printRef.current?.innerHTML ?? '';
    const w = window.open('', '_blank', 'width=900,height=1000');
    if (!w) return;
    // Bản in dựng từ chính bản đọc của phiếu, kèm toàn bộ CSS của trang để giữ định dạng.
    const css = Array.from(document.querySelectorAll('style,link[rel="stylesheet"]'))
      .map((n) => n.outerHTML)
      .join('');
    w.document.write(
      `<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Phiếu đánh giá ${props.form.full_name} ${props.form.period.year}</title>${css}<style>@page{size:A4;margin:15mm}body{background:#fff}</style></head><body>${html}</body></html>`,
    );
    w.document.close();
    w.addEventListener('load', () => w.print());
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex justify-end">
        <Button variant="secondary" onClick={print}>
          <Printer size={16} /> In phiếu
        </Button>
      </div>
      <div className="rounded-lg border border-hairline bg-[#f4f8f1] py-6 shadow-sm">
        <div className="mx-auto max-w-[820px] shadow-md">
          <Paper {...props} />
        </div>
      </div>
      <div ref={printRef} className="hidden">
        <Paper {...props} printMode />
      </div>
    </div>
  );
}
