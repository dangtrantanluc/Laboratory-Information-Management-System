/** Quản lý kỳ đánh giá (Văn phòng / quản trị): tạo kỳ theo năm, hạn, tỷ lệ, Hội đồng. */
import { useState } from 'react';
import { Plus, Users } from 'lucide-react';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { Field, Input, Select } from '@/components/ui/Field';
import { useToast } from '@/context/ToastContext';
import { useAsync } from '@/lib/useAsync';
import { describeError } from '@/lib/errors';
import { formatDate } from '@/lib/format';
import * as api from '@/api/staffEvaluations';

export function PeriodsPanel({ periods, onChanged }: { periods: api.EvalPeriod[]; onChanged: () => void }) {
  const [create, setCreate] = useState(false);
  const [edit, setEdit] = useState<api.EvalPeriod | null>(null);
  return (
    <div className="flex flex-col gap-4">
      <div className="flex justify-end">
        <Button onClick={() => setCreate(true)}>
          <Plus size={16} /> Mở kỳ đánh giá
        </Button>
      </div>
      {periods.map((p) => (
        <Card key={p.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
          <div className="min-w-0">
            <p className="font-semibold text-ink">
              {p.title} <Badge tone={p.status === 'locked' ? 'muted' : 'success'}>{p.status === 'locked' ? 'Đã khoá' : 'Đang mở'}</Badge>
            </p>
            <p className="text-sm text-subink">
              {p.template.name} · Hạn tự đánh giá {formatDate(p.self_deadline ?? undefined)} · Hạn Hội đồng{' '}
              {formatDate(p.council_deadline ?? undefined)} · Tỷ lệ HTXS {p.excellent_quota_pct}%
            </p>
            <p className="text-sm text-subink">
              Hội đồng: {p.council.length ? p.council.map((c) => c.full_name).join(', ') : 'chưa có (lãnh đạo Viện mặc định chấm được)'}
            </p>
          </div>
          {p.status === 'open' && (
            <Button variant="secondary" onClick={() => setEdit(p)}>
              <Users size={16} /> Sửa kỳ / Hội đồng
            </Button>
          )}
        </Card>
      ))}
      {create && (
        <PeriodModal
          onClose={() => setCreate(false)}
          onSaved={() => {
            setCreate(false);
            onChanged();
          }}
        />
      )}
      {edit && (
        <PeriodModal
          period={edit}
          onClose={() => setEdit(null)}
          onSaved={() => {
            setEdit(null);
            onChanged();
          }}
        />
      )}
    </div>
  );
}

function PeriodModal({ period, onClose, onSaved }: { period?: api.EvalPeriod; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const templates = useAsync(() => api.listTemplates(), []);
  // Danh sách người chọn vào Hội đồng = những người trong kỳ (chỉ có sau khi đã tạo kỳ).
  const people = useAsync(() => (period ? api.getOverview(period.id) : Promise.resolve(null)), [period?.id]);
  const [year, setYear] = useState(String(period?.year ?? new Date().getFullYear()));
  const [templateId, setTemplateId] = useState(period?.template.id ?? '');
  const [selfDeadline, setSelfDeadline] = useState(period?.self_deadline ?? '');
  const [councilDeadline, setCouncilDeadline] = useState(period?.council_deadline ?? '');
  const [quota, setQuota] = useState(period?.excellent_quota_pct ?? 20);
  const [council, setCouncil] = useState<Set<string>>(new Set(period?.council.map((c) => c.id) ?? []));
  const [saving, setSaving] = useState(false);
  const tplId = templateId || templates.data?.[0]?.id || '';

  async function save() {
    setSaving(true);
    try {
      if (period)
        await api.updatePeriod(period.id, {
          self_deadline: selfDeadline || null,
          council_deadline: councilDeadline || null,
          excellent_quota_pct: quota,
          council_user_ids: [...council],
        });
      else
        await api.createPeriod({
          year: Number(year),
          template_id: tplId,
          self_deadline: selfDeadline || null,
          council_deadline: councilDeadline || null,
          excellent_quota_pct: quota,
        });
      toast.success(period ? 'Đã cập nhật kỳ' : 'Đã mở kỳ đánh giá');
      onSaved();
    } catch (err) {
      toast.error(describeError(err).title);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={period ? `Sửa ${period.title}` : 'Mở kỳ đánh giá'}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Hủy
          </Button>
          <Button onClick={save} loading={saving} disabled={!tplId}>
            Lưu
          </Button>
        </>
      }
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Field label="Năm" required>
          <Input type="number" value={year} disabled={!!period} onChange={(e) => setYear(e.target.value)} />
        </Field>
        <Field label="Bộ tiêu chí" required>
          <Select value={tplId} disabled={!!period} onChange={(e) => setTemplateId(e.target.value)}>
            {(templates.data ?? []).map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Hạn tự đánh giá">
          <Input type="date" value={selfDeadline} onChange={(e) => setSelfDeadline(e.target.value)} />
        </Field>
        <Field label="Hạn Hội đồng chấm" hint="NĐ 233/2026: xếp loại xong trước 15/12">
          <Input type="date" value={councilDeadline} onChange={(e) => setCouncilDeadline(e.target.value)} />
        </Field>
        <Field label="Tỷ lệ Hoàn thành xuất sắc tối đa" className="sm:col-span-2">
          <Select value={quota} onChange={(e) => setQuota(Number(e.target.value))}>
            <option value={20}>20% số Hoàn thành tốt (mặc định)</option>
            <option value={25}>25% — Viện được công nhận hoàn thành xuất sắc nhiệm vụ</option>
          </Select>
        </Field>
        {period && (
          <Field label="Thành viên Hội đồng đánh giá" hint="Lãnh đạo Viện luôn chấm được" className="sm:col-span-2">
            <div className="max-h-64 overflow-y-auto rounded-lg border border-hairline">
              {(people.data?.rows ?? []).map((r) => (
                <label key={r.user_id} className="flex items-center gap-2 border-b border-hairline px-3 py-1.5 text-sm last:border-0">
                  <input
                    type="checkbox"
                    checked={council.has(r.user_id)}
                    onChange={() =>
                      setCouncil((s) => {
                        const n = new Set(s);
                        if (n.has(r.user_id)) n.delete(r.user_id);
                        else n.add(r.user_id);
                        return n;
                      })
                    }
                  />
                  <span className="text-ink">{r.full_name}</span>
                  <span className="text-xs text-subink">{r.department_name ?? ''}</span>
                </label>
              ))}
            </div>
          </Field>
        )}
      </div>
    </Modal>
  );
}
