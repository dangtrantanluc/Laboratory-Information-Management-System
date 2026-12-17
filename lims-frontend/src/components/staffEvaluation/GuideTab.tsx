/** Tab "Hướng dẫn đánh giá": quy trình + quy tắc tính (khớp staff_eval_scoring.py) + căn cứ. */
import { Card } from '@/components/ui/Card';

const STEPS = [
  ['Viên chức tự đánh giá', 'Mỗi tiêu chí chọn ĐÚNG MỘT mức ở cột "Cá nhân tự chấm", gắn minh chứng (biểu tượng kẹp giấy), kê điểm cộng nếu có. Sang tab ĐGPL điền mục I–II và tự xếp loại, rồi bấm "Nộp phiếu cho Hội đồng".'],
  ['Hội đồng của Viện chấm', 'Cột "Hội đồng" mặc định đồng ý mức tự chấm (hiện mờ). Chỉ chọn lại ở tiêu chí cần điều chỉnh — ô lệch được tô viền cam. Ghi nhận xét, chọn mức Viện đề xuất ở tab ĐGPL mục IV, rồi "Hoàn tất đánh giá, phân loại". Sai thì "Trả lại" kèm lý do.'],
  ['Lãnh đạo Viện chốt', 'Chốt từng phiếu; khi mọi phiếu đã chốt và không vượt tỷ lệ thì khoá kỳ, xuất Excel để nhập lên hệ thống của Trường.'],
];

const RULES = [
  ['Điểm ban đầu', 'Tổng điểm của mức được chọn ở từng tiêu chí (tối đa 100).'],
  ['Điểm cộng', 'Tổng các khoản cộng, không vượt trần của bộ tiêu chí (Mẫu 5.2: 6 điểm).'],
  ['Tổng điểm đánh giá', 'Ban đầu + cộng, không vượt 100 (thang điểm của Nghị định).'],
  ['Hệ số điều chỉnh', 'Mặc định 1. Chỉ Hội đồng đặt, trong khoảng (0; 1], khác 1 phải ghi lý do.'],
  ['Tổng điểm cuối cùng', 'Tổng điểm đánh giá × hệ số, làm tròn MỘT LẦN ở bước cuối tới 1 chữ số thập phân (nửa lên). Làm tròn ở bước trung gian là nguyên nhân hai cột lệch nhau 0,1 điểm.'],
  ['Gợi ý xếp loại', 'Từ 90: Hoàn thành xuất sắc · 70 đến dưới 90: Hoàn thành tốt · 50 đến dưới 70: Hoàn thành · dưới 50: Không hoàn thành.'],
  ['Trường hợp bị chặn', 'Kỷ luật từ khiển trách trở lên / kết luận vi phạm trong năm → Không hoàn thành nhiệm vụ. Làm việc dưới 6 tháng (trừ nghỉ ốm, thai sản theo luật BHXH) → Không xếp loại.'],
  ['Viện đề xuất', 'Không được cao hơn mức gợi ý theo điểm; được thấp hơn kèm lý do (vd để giữ trong tỷ lệ). Kết quả chính thức do Trường quyết định.'],
  ['Tỷ lệ', 'Số đề xuất Hoàn thành xuất sắc không quá 20% số Hoàn thành tốt, tính riêng theo từng bộ tiêu chí (nhóm nhiệm vụ tương đồng); 25% nếu Viện được công nhận hoàn thành xuất sắc nhiệm vụ. Vượt tỷ lệ thì không khoá kỳ được.'],
];

export function GuideTab() {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <Card className="p-5">
        <h3 className="mb-3 font-semibold text-ink">Quy trình</h3>
        <ol className="flex flex-col gap-3 text-sm">
          {STEPS.map(([t, d], i) => (
            <li key={t} className="flex gap-3">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blueberry text-xs font-bold text-white">{i + 1}</span>
              <span>
                <b className="text-ink">{t}.</b> <span className="text-subink">{d}</span>
              </span>
            </li>
          ))}
        </ol>
      </Card>
      <Card className="p-5">
        <h3 className="mb-3 font-semibold text-ink">Quy tắc tính điểm và xếp loại</h3>
        <dl className="flex flex-col gap-2 text-sm">
          {RULES.map(([t, d]) => (
            <div key={t}>
              <dt className="font-medium text-ink">{t}</dt>
              <dd className="text-subink">{d}</dd>
            </div>
          ))}
        </dl>
      </Card>
      <Card className="p-5 lg:col-span-2">
        <h3 className="mb-2 font-semibold text-ink">Căn cứ</h3>
        <ul className="list-disc pl-5 text-sm text-subink">
          <li>Nghị định 233/2026/NĐ-CP (hiệu lực 01/7/2026) — đánh giá, xếp loại chất lượng đơn vị sự nghiệp công lập và viên chức: Điều 12 (ngưỡng điểm, tỷ lệ), Điều 14 (thời gian công tác).</li>
          <li>Nghị định 90/2020/NĐ-CP (sửa đổi bởi NĐ 48/2023) — mẫu phiếu đánh giá, xếp loại chất lượng viên chức.</li>
          <li>Bộ tiêu chí và phân bổ điểm: theo mẫu của Trường ĐH Nông Lâm TP.HCM (Mẫu số 5.2 cho Kỹ thuật viên, Nghiên cứu viên, Kỹ sư).</li>
          <li>Các quy tắc làm tròn, trần điểm cộng, hệ số điều chỉnh là quy ước của Viện để tính nhất quán — Nghị định không quy định chi tiết các điểm này.</li>
        </ul>
      </Card>
    </div>
  );
}
