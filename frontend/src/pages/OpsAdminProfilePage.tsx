import React, { useEffect, useState } from 'react';
import { Bell, Check, Download, ExternalLink, Globe2, ShieldCheck, Trash2 } from 'lucide-react';
import { apiFetch } from '../api';
import { useAuth } from '../AuthContext';
import { DisclaimerBanner, formatRoleLabel, PageHeader, StatusBadge } from '../components/Common';
import { LANG_LABELS, Lang } from '../i18n';

export function NotificationsPage() {
  const [notifs, setNotifs] = useState<any[]>([]);
  const [research, setResearch] = useState<any[]>([]);
  const [title, setTitle] = useState('');
  const [msg, setMsg] = useState('');
  const [due, setDue] = useState('');

  const load = async () => {
    const [n, r] = await Promise.all([apiFetch<any>('/notifications'), apiFetch<any>('/research/saved')]);
    setNotifs(n.notifications || []);
    setResearch(r.items || []);
  };

  useEffect(() => { load().catch(() => {}); }, []);

  const addReminder = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch('/notifications', { method: 'POST', body: JSON.stringify({ title, message: msg, due_date: due || null }) });
    setTitle(''); setMsg(''); setDue('');
    load();
  };

  return (
    <div className="space-y-5">
      <PageHeader title="Notifications, Reminders & Saved Legal Research" subtitle="User-verified reminders (no invented statutory deadlines) and bookmarked laws/topics." />
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900"><Bell className="h-4 w-4 text-navy-700" /> Reminders ({notifs.length})</h2>
          <form onSubmit={addReminder} className="space-y-2 rounded-xl bg-slate-50 p-3">
            <input required placeholder="Reminder title" value={title} onChange={(e) => setTitle(e.target.value)} className="w-full rounded-lg border bg-white px-2.5 py-1.5" />
            <input required placeholder="Details / action note" value={msg} onChange={(e) => setMsg(e.target.value)} className="w-full rounded-lg border bg-white px-2.5 py-1.5" />
            <div className="flex gap-2">
              <input type="date" value={due} onChange={(e) => setDue(e.target.value)} className="rounded-lg border bg-white px-2.5 py-1.5" />
              <button type="submit" className="flex-1 rounded-lg bg-navy-800 py-1.5 font-semibold text-white">Add Reminder</button>
            </div>
          </form>
          {notifs.map((n) => (
            <div key={n.id} className="flex items-start justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 p-3">
              <div>
                <div className="font-bold text-slate-800">{n.title} {n.due_date && <span className="font-mono text-[10px] text-navy-700">({n.due_date})</span>}</div>
                <p className="mt-0.5 text-slate-600">{n.message}</p>
              </div>
              {!n.is_read && (
                <button type="button" onClick={async () => { await apiFetch(`/notifications/${n.id}/read`, { method: 'PATCH' }); load(); }} className="rounded-lg bg-emerald-50 p-1.5 text-emerald-700">
                  <Check className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          ))}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs">
          <h2 className="text-sm font-bold text-slate-900">Saved Legal Research ({research.length})</h2>
          {research.length === 0 ? <p className="text-slate-400">Bookmark laws or Constitution topics to save them here.</p> : research.map((r) => (
            <div key={r.id} className="flex items-start justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 p-3">
              <div>
                <StatusBadge severity="navy">{r.item_type}</StatusBadge>
                <div className="mt-1 font-bold text-slate-800">{r.title}</div>
                <p className="text-slate-600">{r.summary}</p>
              </div>
              <button type="button" onClick={async () => { await apiFetch(`/research/saved/${r.id}`, { method: 'DELETE' }); load(); }} className="text-slate-400 hover:text-rose-600">
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function IntegrationsPage() {
  const [sources, setSources] = useState<any[]>([]);
  const [probeMsg, setProbeMsg] = useState<Record<string, string>>({});

  useEffect(() => {
    apiFetch<any>('/integrations').then((r) => setSources(r.sources || [])).catch(() => {});
  }, []);

  const probe = async (code: string) => {
    const res = await apiFetch<any>(`/integrations/${code}/probe`, { method: 'POST' });
    setProbeMsg((p) => ({ ...p, [code]: res.message }));
  };

  return (
    <div className="space-y-5">
      <PageHeader title="Official Legal & Karnataka Land Data Integration Hub" subtitle="Honest adapter status for Bhoomi, Dishaank, Kaveri, Mojini, GDA, eCourts, High Court of Karnataka, India Code & LIMBS." />
      <DisclaimerBanner tone="amber" title="No Unauthorized Scraping or Fake Live Claims">
        Manual official link-outs are clearly labeled below. NyayaSaathi never scrapes restricted portals, bypasses CAPTCHAs, or simulates official government verification.
      </DisclaimerBanner>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        {sources.map((s) => (
          <div key={s.code} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm text-xs space-y-2">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-1.5 font-bold text-slate-900"><Globe2 className="h-4 w-4 text-navy-700" /> {s.name}</div>
              <StatusBadge severity={s.status === 'local_curated_kb' ? 'green' : 'amber'}>{s.category}</StatusBadge>
            </div>
            <div className="rounded-lg bg-slate-50 px-2.5 py-1.5 text-[11px] font-semibold text-slate-700">{s.status_label}</div>
            <p className="text-slate-600"><strong>Scope:</strong> {s.capabilities}</p>
            <p className="text-slate-500">{s.notes}</p>
            {probeMsg[s.code] && <div className="rounded-lg bg-amber-50 p-2 text-[10px] text-amber-900">{probeMsg[s.code]}</div>}
            <div className="flex items-center justify-between pt-1">
              <a href={s.official_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold text-navy-700 hover:underline">
                Official Portal <ExternalLink className="h-3 w-3" />
              </a>
              <button type="button" onClick={() => probe(s.code)} className="rounded-lg border border-slate-300 px-2.5 py-1 text-[11px] font-medium hover:bg-slate-50">
                Check Adapter
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AdminPage() {
  const { user, hasAdminOrAuditorAccess } = useAuth();
  const [logs, setLogs] = useState<any[]>([]);
  const [users, setUsers] = useState<any[]>([]);
  const [updates, setUpdates] = useState<any[]>([]);
  const [updTopic, setUpdTopic] = useState('');
  const [updSum, setUpdSum] = useState('');
  const [error, setError] = useState('');

  const load = async () => {
    try {
      const upRes = await apiFetch<any>('/admin/legal-updates');
      setUpdates(upRes.updates || []);
      if (user?.role === 'admin' || user?.role === 'auditor') {
        const [lRes, uRes] = await Promise.all([apiFetch<any>('/admin/audit-logs?limit=40'), apiFetch<any>('/admin/users')]);
        setLogs(lRes.logs || []);
        setUsers(uRes.users || []);
      }
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => { load(); }, []);

  if (!hasAdminOrAuditorAccess || error) {
    return (
      <div className="space-y-4">
        <PageHeader title="Admin & Legal Knowledge Management" />
        <DisclaimerBanner tone="danger" title="Restricted">{error || 'Only Platform Admin, System Auditor, or Legal Researcher can access this area.'}</DisclaimerBanner>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader title="Admin, Legal Updates & Security Audit Logs" subtitle="Versioned legal knowledge maintenance, user accounts, and immutable RBAC audit trail." />
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm text-xs space-y-3">
          <h2 className="text-sm font-bold text-slate-900">Legal Update Log ({updates.length})</h2>
          {(user?.role === 'admin' || user?.role === 'legal_researcher') && (
            <form onSubmit={async (e) => {
              e.preventDefault();
              await apiFetch('/admin/legal-updates', { method: 'POST', body: JSON.stringify({ act_or_topic: updTopic, summary: updSum }) });
              setUpdTopic(''); setUpdSum(''); load();
            }} className="space-y-2 rounded-xl bg-slate-50 p-3">
              <input required placeholder="Act / notification topic" value={updTopic} onChange={(e) => setUpdTopic(e.target.value)} className="w-full rounded-lg border bg-white px-2.5 py-1.5" />
              <textarea required placeholder="Update summary & source checked" value={updSum} onChange={(e) => setUpdSum(e.target.value)} className="w-full rounded-lg border bg-white px-2.5 py-1.5" />
              <button type="submit" className="rounded-lg bg-navy-800 px-3 py-1.5 font-semibold text-white">Log Verified Legal Update</button>
            </form>
          )}
          {updates.map((u) => (
            <div key={u.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <div className="font-bold text-slate-800">{u.act_or_topic}</div>
              <p className="text-slate-600">{u.summary}</p>
            </div>
          ))}
        </div>

        {(user?.role === 'admin' || user?.role === 'auditor') && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm text-xs space-y-2">
            <h2 className="flex items-center gap-1.5 text-sm font-bold text-slate-900"><ShieldCheck className="h-4 w-4 text-navy-700" /> Registered Accounts ({users.length})</h2>
            <div className="max-h-72 space-y-1.5 overflow-y-auto">
              {users.map((u) => (
                <div key={u.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                  <div>
                    <div className="font-semibold text-slate-800">{u.full_name}</div>
                    <div className="text-[10px] text-slate-500">{u.email}</div>
                  </div>
                  <StatusBadge severity="navy">{formatRoleLabel(u.role)}</StatusBadge>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {(user?.role === 'admin' || user?.role === 'auditor') && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm text-xs">
          <h2 className="mb-3 text-sm font-bold text-slate-900">Recent Immutable Audit Logs ({logs.length})</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="bg-slate-100 text-slate-600">
                <tr><th className="p-2">Time</th><th className="p-2">Actor</th><th className="p-2">Role</th><th className="p-2">Action</th><th className="p-2">Resource</th><th className="p-2">Status</th></tr>
              </thead>
              <tbody>
                {logs.map((l) => (
                  <tr key={l.id} className="border-t border-slate-100">
                    <td className="p-2 font-mono text-[10px]">{new Date(l.created_at).toLocaleString()}</td>
                    <td className="p-2">{l.actor_email || '—'}</td>
                    <td className="p-2">{l.actor_role || '—'}</td>
                    <td className="p-2 font-semibold">{l.action}</td>
                    <td className="p-2">{l.resource_type}</td>
                    <td className="p-2"><StatusBadge severity={l.status_code >= 400 ? 'red' : 'green'}>{l.status_code}</StatusBadge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export function ProfilePage() {
  const { user, lang, setLang, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [district, setDistrict] = useState(user?.district || '');

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch('/auth/me', { method: 'PATCH', body: JSON.stringify({ full_name: fullName, district, preferred_lang: lang }) });
    await refreshUser();
    alert('Profile updated.');
  };

  const exportData = async () => {
    const data = await apiFetch<any>('/auth/export-my-data', { method: 'POST' });
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'nyayasaathi-my-data.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="max-w-2xl space-y-5">
      <PageHeader title="Profile, Language & Privacy Controls" subtitle="Manage your preferred language (English/Kannada/Hindi), personal details, and data export." />
      <form onSubmit={save} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs">
        <div className="flex items-center gap-2"><StatusBadge severity="navy">{formatRoleLabel(user?.role || '')}</StatusBadge>{user?.is_demo && <StatusBadge severity="amber">DEMO</StatusBadge>}</div>
        <div><label className="mb-1 block font-semibold text-slate-700">Email</label><input disabled value={user?.email || ''} className="w-full rounded-lg border bg-slate-100 px-3 py-2" /></div>
        <div><label className="mb-1 block font-semibold text-slate-700">Full Name</label><input value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full rounded-lg border px-3 py-2" /></div>
        <div><label className="mb-1 block font-semibold text-slate-700">Karnataka District</label><input value={district} onChange={(e) => setDistrict(e.target.value)} className="w-full rounded-lg border px-3 py-2" /></div>
        <div>
          <label className="mb-1 block font-semibold text-slate-700">Preferred Language</label>
          <div className="flex gap-2">
            {(['en', 'kn', 'hi'] as Lang[]).map((l) => (
              <button key={l} type="button" onClick={() => setLang(l)} className={`rounded-lg border px-3 py-1.5 font-semibold ${lang === l ? 'border-navy-800 bg-navy-800 text-white' : 'border-slate-300 bg-white'}`}>
                {LANG_LABELS[l]}
              </button>
            ))}
          </div>
        </div>
        <button type="submit" className="rounded-xl bg-navy-800 px-4 py-2 text-sm font-semibold text-white">Save Profile</button>
      </form>

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs">
        <h3 className="text-sm font-bold text-slate-900">Data Rights & Export</h3>
        <p className="text-slate-600">Download a JSON archive of your account profile, document hashes, property projects, cases, and saved legal research.</p>
        <button type="button" onClick={exportData} className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-3.5 py-2 font-semibold hover:bg-slate-50">
          <Download className="h-4 w-4" /> Export My Data (JSON)
        </button>
      </div>
    </div>
  );
}
