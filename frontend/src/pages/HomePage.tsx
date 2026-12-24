import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Bell,
  BookOpen,
  Briefcase,
  Calendar,
  FileSearch,
  GraduationCap,
  Landmark,
  ShieldCheck,
} from 'lucide-react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { apiFetch } from '../api';
import { useAuth } from '../AuthContext';
import { DisclaimerBanner, formatRoleLabel, StatCard, StatusBadge } from '../components/Common';
import { tr } from '../i18n';
import { ALL_NAV_ITEMS, getRoleConfig } from '../roleConfig';

export function HomePage() {
  const { user, lang } = useAuth();
  const navigate = useNavigate();
  const [summary, setSummary] = useState<any>(null);
  const [err, setErr] = useState('');
  const roleCfg = getRoleConfig(user?.role);

  useEffect(() => {
    apiFetch('/dashboard/summary')
      .then(setSummary)
      .catch((e) => setErr(e.message));
  }, []);

  const counts = summary?.counts || {};
  const role = user?.role || 'citizen';

  // Tailored stat cards per role so every user sees what actually matters to them!
  let statCards: { label: string; value: number; icon: any; accent?: string; to: string }[] = [];
  if (role === 'student') {
    statCards = [
      { label: 'Private Drafts', value: counts.student_reports ?? 0, icon: GraduationCap, accent: 'bg-purple-50 text-purple-700', to: '/student' },
      { label: 'My Documents', value: counts.documents ?? 0, icon: FileSearch, to: '/documents' },
      { label: 'My Cases', value: counts.cases ?? 0, icon: Briefcase, accent: 'bg-indigo-50 text-indigo-700', to: '/cases' },
      { label: 'Appointments', value: counts.appointments ?? 0, icon: Calendar, accent: 'bg-sky-50 text-sky-700', to: '/appointments' },
      { label: 'Unread Alerts', value: counts.unread_notifications ?? 0, icon: Bell, accent: 'bg-amber-50 text-amber-700', to: '/notifications' },
      { label: 'Laws Indexed', value: counts.laws_indexed ?? 0, icon: BookOpen, to: '/laws' },
    ];
  } else if (role === 'govt_legal_officer' || role === 'govt_dept_officer' || role === 'auditor' || role === 'admin') {
    statCards = [
      { label: 'Court Orders', value: counts.govt_orders ?? 0, icon: ShieldCheck, accent: 'bg-emerald-50 text-emerald-700', to: '/govt-compliance' },
      { label: 'Uploaded Files', value: counts.documents ?? 0, icon: FileSearch, to: '/documents' },
      { label: 'Unread Alerts', value: counts.unread_notifications ?? 0, icon: Bell, accent: 'bg-amber-50 text-amber-700', to: '/notifications' },
      { label: 'Laws Indexed', value: counts.laws_indexed ?? 0, icon: BookOpen, to: '/laws' },
    ];
  } else if (role === 'land_buyer' || role === 'land_seller') {
    statCards = [
      { label: 'Property Files', value: counts.land_projects ?? 0, icon: Landmark, accent: 'bg-emerald-50 text-emerald-700', to: '/land' },
      { label: 'My Documents', value: counts.documents ?? 0, icon: FileSearch, to: '/documents' },
      { label: 'Appointments', value: counts.appointments ?? 0, icon: Calendar, accent: 'bg-sky-50 text-sky-700', to: '/appointments' },
      { label: 'Unread Alerts', value: counts.unread_notifications ?? 0, icon: Bell, accent: 'bg-amber-50 text-amber-700', to: '/notifications' },
      { label: 'Saved Research', value: counts.saved_research ?? 0, icon: BookOpen, to: '/notifications' },
    ];
  } else {
    statCards = [
      { label: 'My Documents', value: counts.documents ?? 0, icon: FileSearch, to: '/documents' },
      { label: 'Active Cases', value: counts.cases ?? 0, icon: Briefcase, accent: 'bg-indigo-50 text-indigo-700', to: '/cases' },
      { label: 'Appointments', value: counts.appointments ?? 0, icon: Calendar, accent: 'bg-sky-50 text-sky-700', to: '/appointments' },
      { label: 'Unread Alerts', value: counts.unread_notifications ?? 0, icon: Bell, accent: 'bg-amber-50 text-amber-700', to: '/notifications' },
      { label: 'Laws Indexed', value: counts.laws_indexed ?? 0, icon: BookOpen, to: '/laws' },
    ];
  }

  const quickActions = roleCfg.quickActions
    .map((id) => ALL_NAV_ITEMS[id])
    .filter(Boolean);

  const chartData = statCards.map((s) => ({ name: s.label.split(' ')[0], value: Number(s.value || 0) }));

  return (
    <div className="space-y-6">
      <div className={`rounded-3xl bg-gradient-to-r ${roleCfg.heroGradient} p-6 text-white shadow-lg`}>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="mb-1 flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-gold-500/20 px-2.5 py-0.5 text-[11px] font-semibold text-gold-400">
                {formatRoleLabel(role)}
              </span>
              <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] text-slate-100">
                {roleCfg.workspaceTitle}
              </span>
              {user?.is_demo && (
                <span className="rounded-full bg-amber-400/20 px-2.5 py-0.5 text-[11px] text-amber-200">
                  DEMO ACCOUNT
                </span>
              )}
            </div>
            <h1 className="text-2xl font-bold tracking-tight">
              {tr(lang, 'welcome')}, {user?.full_name}
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-100/90">{roleCfg.heroSubtitle}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => navigate(roleCfg.primaryCTA.to)}
              className="rounded-xl bg-gold-500 px-4 py-2 text-xs font-semibold text-navy-950 shadow hover:bg-gold-400"
            >
              {roleCfg.primaryCTA.label}
            </button>
            <button
              type="button"
              onClick={() => navigate(roleCfg.secondaryCTA.to)}
              className="rounded-xl border border-white/25 bg-white/10 px-4 py-2 text-xs font-semibold text-white hover:bg-white/20"
            >
              {roleCfg.secondaryCTA.label}
            </button>
          </div>
        </div>
      </div>

      {err && <DisclaimerBanner tone="danger">{err}</DisclaimerBanner>}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {statCards.map((sc) => (
          <StatCard key={sc.label} label={sc.label} value={sc.value} icon={sc.icon} accent={sc.accent} onClick={() => navigate(sc.to)} />
        ))}
      </div>

      <section>
        <h2 className="mb-3 text-sm font-bold uppercase tracking-wider text-slate-600">
          {roleCfg.workspaceTitle} — Tools
        </h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {quickActions.map((qa) => {
            const Icon = qa.icon;
            return (
              <button
                key={qa.to}
                type="button"
                onClick={() => navigate(qa.to)}
                className="group flex items-start gap-3 rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-navy-300 hover:shadow"
              >
                <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${qa.cls}`}>
                  <Icon className="h-5 w-5" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-1">
                    <span className="text-sm font-semibold text-slate-900">{tr(lang, qa.key)}</span>
                    <ArrowRight className="h-3.5 w-3.5 text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-navy-700" />
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500">{qa.desc}</p>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-1 text-sm font-bold text-slate-900">Your Workspace Summary</h3>
          <p className="mb-4 text-xs text-slate-500">Live counts for your {formatRoleLabel(role)} account</p>
          <div className="h-48 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="value" fill="#1e3a5f" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">Notifications &amp; Reminders</h3>
            <button type="button" onClick={() => navigate('/notifications')} className="text-xs font-medium text-navy-700 hover:underline">View all</button>
          </div>
          {(summary?.recent_notifications || []).length === 0 ? (
            <p className="py-8 text-center text-xs text-slate-500">No reminders yet.</p>
          ) : (
            <div className="space-y-2.5">
              {summary.recent_notifications.map((n: any) => (
                <div key={n.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-800">{n.title}</span>
                    {!n.is_read && <StatusBadge severity="amber">Unread</StatusBadge>}
                  </div>
                  <p className="mt-1 text-slate-600">{n.message}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">Recent Documents &amp; Activity</h3>
            <button type="button" onClick={() => navigate('/documents')} className="text-xs font-medium text-navy-700 hover:underline">Open</button>
          </div>
          {(summary?.recent_documents || []).length > 0 ? (
            <div className="mb-3 space-y-2">
              {summary.recent_documents.map((d: any) => (
                <div key={d.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs">
                  <span className="truncate font-medium text-slate-800">{d.filename}</span>
                  <StatusBadge severity="navy">{d.doc_type}</StatusBadge>
                </div>
              ))}
            </div>
          ) : (
            <p className="mb-3 text-xs text-slate-500">No documents uploaded yet.</p>
          )}
          <div className="border-t border-slate-100 pt-2.5">
            <div className="mb-1.5 text-[11px] font-semibold uppercase text-slate-400">Recent Activity</div>
            {(summary?.recent_activity || []).slice(0, 4).map((a: any) => (
              <div key={a.id} className="flex items-center justify-between py-1 text-[11px] text-slate-600">
                <span>{a.action}</span>
                <span className="text-slate-400">{new Date(a.created_at).toLocaleDateString()}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
