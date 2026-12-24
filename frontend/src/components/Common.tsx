import React from 'react';
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from 'lucide-react';

export function StatusBadge({
  severity,
  children,
}: {
  severity: 'green' | 'amber' | 'red' | 'grey' | 'navy';
  children: React.ReactNode;
}) {
  const styles = {
    green: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    amber: 'bg-amber-50 text-amber-800 border-amber-200',
    red: 'bg-rose-50 text-rose-800 border-rose-200',
    grey: 'bg-slate-100 text-slate-700 border-slate-200',
    navy: 'bg-navy-50 text-navy-800 border-navy-200',
  }[severity];
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${styles}`}>
      {children}
    </span>
  );
}

export function DisclaimerBanner({
  tone = 'amber',
  title,
  children,
}: {
  tone?: 'amber' | 'info' | 'danger' | 'success';
  title?: string;
  children: React.ReactNode;
}) {
  const cfg = {
    amber: { cls: 'bg-amber-50 border-amber-200 text-amber-900', Icon: AlertTriangle },
    info: { cls: 'bg-sky-50 border-sky-200 text-sky-900', Icon: Info },
    danger: { cls: 'bg-rose-50 border-rose-200 text-rose-900', Icon: ShieldAlert },
    success: { cls: 'bg-emerald-50 border-emerald-200 text-emerald-900', Icon: CheckCircle2 },
  }[tone];
  const Icon = cfg.Icon;
  return (
    <div className={`flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-xs leading-relaxed ${cfg.cls}`}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div>
        {title && <strong className="mr-1 font-semibold">{title}:</strong>}
        {children}
      </div>
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-600">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function StatCard({
  label,
  value,
  icon: Icon,
  accent = 'bg-navy-50 text-navy-700',
  onClick,
}: {
  label: string;
  value: number | string;
  icon: any;
  accent?: string;
  onClick?: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex w-full items-center gap-3.5 rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-navy-300 hover:shadow"
    >
      <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${accent}`}>
        <Icon className="h-5 w-5" />
      </div>
      <div className="min-w-0">
        <div className="text-2xl font-bold text-slate-900">{value}</div>
        <div className="truncate text-xs font-medium text-slate-500">{label}</div>
      </div>
    </button>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: any;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
      <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-500">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-slate-500">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function formatRoleLabel(role: string): string {
  const map: Record<string, string> = {
    citizen: 'Citizen',
    land_buyer: 'Land Buyer',
    land_seller: 'Land Seller',
    student: 'Student',
    advocate: 'Advocate',
    legal_researcher: 'Legal Researcher',
    admin: 'Platform Admin',
    govt_dept_officer: 'Govt Dept Officer',
    govt_legal_officer: 'Govt Legal Officer',
    auditor: 'System Auditor',
  };
  return map[role] || role;
}
