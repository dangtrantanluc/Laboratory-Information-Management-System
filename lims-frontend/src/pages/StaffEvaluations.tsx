/**
 * Đánh giá, xếp loại chất lượng viên chức — dùng NỘI BỘ Viện (m55).
 *
 * Thanh tab xanh bám hệ thống của Trường: "Đánh giá cá nhân" · "ĐGPL theo NĐ 90/2020/NĐ-CP"
 * · "Hướng dẫn đánh giá"; thêm "Hội đồng · Tổng hợp" (Hội đồng / lãnh đạo / Văn phòng) và
 * "Kỳ đánh giá" (Văn phòng). Trạng thái nằm trên URL (?period=&tab=&form=) để thông báo
 * mở đúng phiếu và nút Back chạy đúng.
 */
import { useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ArrowLeft, BookOpen, ClipboardCheck, FileSignature, Settings, UserCheck, UserCircle2, Users } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/States';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { useAsync } from '@/lib/useAsync';
import { describeError } from '@/lib/errors';
import { hasPermission } from '@/lib/rbac';
import { cn } from '@/lib/cn';
import * as api from '@/api/staffEvaluations';
import { EvalFormView } from '@/components/staffEvaluation/EvalFormView';
import { GuideTab } from '@/components/staffEvaluation/GuideTab';
import { OverviewTab } from '@/components/staffEvaluation/OverviewTab';
import { PeriodsPanel } from '@/components/staffEvaluation/PeriodsPanel';

type Tab = 'score' | 'nd90' | 'guide' | 'council' | 'periods';

export function StaffEvaluations() {
  const { user } = useAuth();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const periodsQ = useAsync(() => api.listPeriods(), []);
  const periods = periodsQ.data ?? [];
  const periodId =
    params.get('period') ?? (periods.find((p) => p.status === 'open') ?? periods[0])?.id ?? null;
  const period = periods.find((p) => p.id === periodId) ?? null;
  const formParam = params.get('form');
  const canManage = hasPermission(user, 'staff_evaluation', 'manage');
  const tab = (params.get('tab') as Tab) || 'score';

  function update(next: Record<string, string | null>) {
    const p = new URLSearchParams(params);
    for (const [k, v] of Object.entries(next)) {
      if (v === null) p.delete(k);
      else p.set(k, v);
    }
    setParams(p);
  }

  const formQ = useAsync(
    () =>
      formParam
        ? api.getForm(formParam)
        : periodId
          ? api.getMyForm(periodId)
          : Promise.resolve(null),
    [formParam, periodId],
  );
  const form = formQ.data ?? null;

  // Mở từ thông báo (?form=…): đồng bộ kỳ theo phiếu.
  useEffect(() => {
    if (form && formParam && params.get('period') !== form.period.id) update({ period: form.period.id });
  }, [form?.id]); // chỉ khi đổi phiếu

  async function start() {
    if (!periodId) return;
    try {
      await api.startMyForm(periodId);
      formQ.reload();
    } catch (err) {
      toast.error(describeError(err).title);
    }
  }

  const tabs: { key: Tab; label: string; icon: React.ReactNode; show: boolean }[] = [
    { key: 'score', label: 'Đánh giá cá nhân', icon: <UserCheck size={17} />, show: true },
    { key: 'nd90', label: 'ĐGPL theo NĐ 90/2020/NĐ-CP', icon: <FileSignature size={17} />, show: true },
    { key: 'guide', label: 'Hướng dẫn đánh giá', icon: <BookOpen size={17} />, show: true },
    { key: 'council', label: 'Hội đồng · Tổng hợp', icon: <Users size={17} />, show: !!period?.can_view_all },
    { key: 'periods', label: 'Kỳ đánh giá', icon: <Settings size={17} />, show: canManage },
  ];

  let body: React.ReactNode;
  if (periodsQ.error) body = <ErrorState error={periodsQ.error} onRetry={periodsQ.reload} />;
  else if (periodsQ.loading && !periodsQ.data) body = <LoadingState />;
  else if (tab === 'guide') body = <GuideTab />;
  else if (tab === 'periods' && canManage) body = <PeriodsPanel periods={periods} onChanged={periodsQ.reload} />;
  else if (!period)
    body = (
      <Card>
        <EmptyState
          title="Chưa có kỳ đánh giá nào"
          description={canManage ? 'Vào tab "Kỳ đánh giá" để mở kỳ cho năm nay.' : 'Văn phòng chưa mở kỳ đánh giá.'}
        />
      </Card>
    );
  else if (tab === 'council' && period.can_view_all)
    body = <OverviewTab periodId={period.id} onOpen={(id) => update({ form: id, tab: 'score' })} />;
  else if (formQ.error) body = <ErrorState error={formQ.error} onRetry={formQ.reload} />;
  else if (formQ.loading && !formQ.data) body = <LoadingState />;
  else if (!form)
    body = (
      <Card>
        <EmptyState
          icon={<ClipboardCheck size={24} />}
          title={`Bạn chưa lập phiếu tự đánh giá ${period.title.toLowerCase()}`}
          description={`Bộ tiêu chí: ${period.template.name}.`}
          action={period.status === 'open' ? <Button onClick={start}>Bắt đầu tự đánh giá</Button> : undefined}
        />
      </Card>
    );
  else
    body = (
      <EvalFormView
        key={form.id}
        form={form}
        tab={tab === 'nd90' ? 'nd90' : 'score'}
        onChanged={() => formQ.reload()}
      />
    );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-stretch overflow-hidden rounded-lg bg-[#43913f] text-white shadow-sm">
        {tabs
          .filter((t) => t.show)
          .map((t) => (
            <button
              key={t.key}
              type="button"
              onClick={() => update({ tab: t.key })}
              className={cn(
                'flex items-center gap-1.5 border-b-[3px] px-4 py-3 text-[15px] font-semibold transition-colors',
                tab === t.key ? 'border-[#f5e400] bg-black/10 text-[#fff59d]' : 'border-transparent hover:bg-black/5',
              )}
            >
              {t.icon} {t.label}
            </button>
          ))}
        <div className="ml-auto flex items-center gap-2 px-3 py-2">
          {periods.length > 0 && (
            <select
              aria-label="Kỳ đánh giá"
              value={periodId ?? ''}
              onChange={(e) => update({ period: e.target.value, form: null })}
              className="rounded-md border-0 bg-white px-2 py-1.5 text-sm font-medium text-ink"
            >
              {periods.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                </option>
              ))}
            </select>
          )}
          {form && (tab === 'score' || tab === 'nd90') && (
            <span className="hidden items-center gap-1.5 rounded-md bg-white px-3 py-1.5 text-sm font-medium text-ink sm:inline-flex">
              <UserCircle2 size={16} /> {form.full_name}
            </span>
          )}
        </div>
      </div>

      {formParam && (tab === 'score' || tab === 'nd90') && (
        <div>
          <Button variant="ghost" size="sm" onClick={() => update({ form: null, tab: 'council' })}>
            <ArrowLeft size={14} /> Về bảng tổng hợp
          </Button>
        </div>
      )}

      {body}
    </div>
  );
}
