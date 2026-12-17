/**
 * Bảng mẫu trên phiếu nhận BM 7.1.01 — mỗi dòng một mẫu (hoặc một nhóm mẫu cùng chỉ
 * tiêu), đúng 5 cột của phiếu giấy. Sổ nhận mẫu BM 6.4/07 in mỗi dòng thành một hàng con.
 *
 * "Tên mẫu" là tên/ký hiệu khách ghi để nhận diện mẫu (VD "KG121 (2257)", "Mẫu đất A");
 * "Mô tả mẫu" là tình trạng mẫu (bao bì, bảo quản, rắn/lỏng, màu…) — mặt sau, khoản 3.
 */
import { Plus, Trash2 } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import type { IntakeSampleLine } from '@/types/intakeForm';

export type LineDraft = { sample_name: string; quantity: string; tests: string; method: string; description: string };

export const emptyLine = (): LineDraft => ({ sample_name: '', quantity: '', tests: '', method: '', description: '' });

export const toDraft = (l: IntakeSampleLine): LineDraft => ({
  sample_name: l.sample_name,
  quantity: l.quantity ? String(l.quantity) : '',
  tests: l.tests ?? '',
  method: l.method ?? '',
  description: l.description ?? '',
});

/** Bỏ dòng không có tên mẫu — dòng trống thừa trên form không phải lỗi. */
export const fromDrafts = (ls: LineDraft[]): IntakeSampleLine[] =>
  ls
    .filter((l) => l.sample_name.trim())
    .map((l) => ({
      sample_name: l.sample_name.trim(),
      quantity: l.quantity ? Number(l.quantity) : null,
      tests: l.tests.trim() || null,
      method: l.method.trim() || null,
      description: l.description.trim() || null,
    }));

const cell =
  'w-full rounded-md border border-hairline bg-surface px-2 py-1.5 text-sm text-ink focus:border-blueberry focus:outline-none';

export function IntakeSampleLinesEditor({
  lines, onChange, disabled,
}: {
  lines: LineDraft[];
  onChange: (next: LineDraft[]) => void;
  disabled?: boolean;
}) {
  const set = (i: number, k: keyof LineDraft, v: string) =>
    onChange(lines.map((l, j) => (j === i ? { ...l, [k]: v } : l)));

  return (
    <div className="flex flex-col gap-2">
      <div className="overflow-x-auto rounded-lg border border-hairline scrollbar-thin">
        <table className="w-full min-w-[820px] border-collapse text-sm">
          <thead className="bg-plate text-left text-xs text-subink">
            <tr>
              <th className="w-10 px-2 py-1.5 text-center">Stt</th>
              <th className="w-[22%] px-2 py-1.5">Tên mẫu / ký hiệu *</th>
              <th className="w-16 px-2 py-1.5">SL</th>
              <th className="w-[24%] px-2 py-1.5">Chỉ tiêu kiểm nghiệm</th>
              <th className="w-[18%] px-2 py-1.5">Phương pháp thử</th>
              <th className="px-2 py-1.5">Mô tả mẫu</th>
              <th className="w-9" />
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline align-top">
            {lines.map((l, i) => (
              <tr key={i}>
                <td className="px-2 py-1.5 text-center text-subink">{i + 1}</td>
                <td className="px-1 py-1">
                  <textarea rows={2} className={cell} value={l.sample_name} disabled={disabled}
                    placeholder="VD: KG121 (2257)" onChange={(e) => set(i, 'sample_name', e.target.value)} />
                </td>
                <td className="px-1 py-1">
                  <input type="number" min={1} className={cell} value={l.quantity} disabled={disabled}
                    onChange={(e) => set(i, 'quantity', e.target.value)} />
                </td>
                <td className="px-1 py-1">
                  <textarea rows={2} className={cell} value={l.tests} disabled={disabled}
                    placeholder="VD: pH, Nitơ (N), E. coli" onChange={(e) => set(i, 'tests', e.target.value)} />
                </td>
                <td className="px-1 py-1">
                  <textarea rows={2} className={cell} value={l.method} disabled={disabled}
                    onChange={(e) => set(i, 'method', e.target.value)} />
                </td>
                <td className="px-1 py-1">
                  <textarea rows={2} className={cell} value={l.description} disabled={disabled}
                    placeholder="Bao bì, bảo quản, rắn/lỏng, màu…" onChange={(e) => set(i, 'description', e.target.value)} />
                </td>
                <td className="px-1 py-1 text-center">
                  {!disabled && (
                    <button
                      type="button"
                      title="Xoá dòng"
                      className="rounded p-1.5 text-stem hover:bg-overdue/10 hover:text-overdue"
                      onClick={() => onChange(lines.length > 1 ? lines.filter((_, j) => j !== i) : [emptyLine()])}
                    >
                      <Trash2 size={14} />
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!disabled && (
        <div>
          <Button type="button" size="sm" variant="secondary" onClick={() => onChange([...lines, emptyLine()])}>
            <Plus size={14} /> Thêm dòng mẫu
          </Button>
        </div>
      )}
    </div>
  );
}
