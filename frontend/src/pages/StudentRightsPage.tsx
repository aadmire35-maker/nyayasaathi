import React, { useEffect, useState } from 'react';
import { GraduationCap, Lock, Trash2 } from 'lucide-react';
import { apiFetch } from '../api';
import { DisclaimerBanner, PageHeader, StatusBadge } from '../components/Common';

export function StudentRightsPage() {
  const [topics, setTopics] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [selectedTopic, setSelectedTopic] = useState<any | null>(null);
  const [summary, setSummary] = useState('');
  const [instType, setInstType] = useState('College / University');

  const loadAll = async () => {
    const [tRes, rRes] = await Promise.all([apiFetch<any>('/student/topics'), apiFetch<any>('/student/reports')]);
    setTopics(tRes.topics || []);
    setReports(rRes.reports || []);
    if (!selectedTopic && tRes.topics?.length) setSelectedTopic(tRes.topics[0]);
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  const submitDraft = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTopic || summary.trim().length < 10) return;
    await apiFetch('/student/reports', {
      method: 'POST',
      body: JSON.stringify({ topic: selectedTopic.id, institution_type: instType, incident_summary: summary }),
    });
    setSummary('');
    loadAll();
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Student Legal Help & Confidential Support"
        subtitle="You deserve a safe campus. Prepare confidential drafts, check anti-ragging escalation steps, and keep evidence safe — nothing is auto-sent to any college."
      />

      <DisclaimerBanner tone="info" title="Privacy Guarantee & Helpline Verification">
        Reports saved here are strictly <strong>private drafts</strong>. They are NEVER disclosed automatically to colleges, hostels, or other users. For immediate physical danger call <strong>112</strong>. Verify all national/institutional helpline numbers (e.g., UGC Anti-Ragging) directly on official portals before production deployment.
      </DisclaimerBanner>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="space-y-1.5 lg:col-span-4">
          <div className="text-xs font-bold uppercase tracking-wider text-slate-500">Topics</div>
          {topics.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setSelectedTopic(t)}
              className={`flex w-full items-center gap-2 rounded-xl border px-3 py-2.5 text-left text-xs font-medium transition ${
                selectedTopic?.id === t.id ? 'border-purple-600 bg-purple-50 text-purple-900' : 'border-slate-200 bg-white hover:bg-slate-50'
              }`}
            >
              <GraduationCap className="h-4 w-4 shrink-0" />
              {t.title}
            </button>
          ))}
        </div>

        <div className="space-y-4 lg:col-span-8">
          {selectedTopic && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-lg font-bold text-slate-900">{selectedTopic.title}</h2>
                <StatusBadge severity="navy"><Lock className="h-3 w-3" /> Private Mode</StatusBadge>
              </div>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                <div className="rounded-xl bg-slate-50 p-3">
                  <div className="mb-1 font-bold text-slate-800">Relevant Provisions</div>
                  <ul className="list-disc pl-4 space-y-0.5 text-slate-600">{selectedTopic.laws.map((l: string) => <li key={l}>{l}</li>)}</ul>
                </div>
                <div className="rounded-xl bg-purple-50 p-3">
                  <div className="mb-1 font-bold text-purple-900">Escalation Steps</div>
                  <ol className="list-decimal pl-4 space-y-0.5 text-purple-800">{selectedTopic.escalation.map((l: string) => <li key={l}>{l}</li>)}</ol>
                </div>
                <div className="rounded-xl bg-sky-50 p-3">
                  <div className="mb-1 font-bold text-sky-900">Evidence Checklist</div>
                  <ul className="list-disc pl-4 space-y-0.5 text-sky-800">{selectedTopic.evidence.map((l: string) => <li key={l}>{l}</li>)}</ul>
                </div>
              </div>

              <form onSubmit={submitDraft} className="space-y-2.5 border-t border-slate-100 pt-3">
                <h3 className="font-bold text-slate-800">Save Confidential Incident Description & Draft</h3>
                <select value={instType} onChange={(e) => setInstType(e.target.value)} className="w-full rounded-lg border px-3 py-2 sm:w-64">
                  <option>College / University</option>
                  <option>Engineering / Medical Campus</option>
                  <option>Hostel / PG</option>
                  <option>School / Pre-University (PU)</option>
                </select>
                <textarea
                  rows={3}
                  required
                  minLength={10}
                  value={summary}
                  onChange={(e) => setSummary(e.target.value)}
                  placeholder="Take your time and describe what happened (stays strictly private to your account)..."
                  className="w-full rounded-xl border border-slate-300 p-3"
                />
                <button type="submit" className="rounded-xl bg-purple-700 px-4 py-2 font-semibold text-white hover:bg-purple-800">
                  Save Private Draft & Generate Guidance
                </button>
              </form>
            </div>
          )}

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h3 className="text-sm font-bold text-slate-900">My Confidential Drafts ({reports.length})</h3>
            {reports.length === 0 ? (
              <p className="text-xs text-slate-400">No private drafts saved yet.</p>
            ) : (
              reports.map((r) => (
                <div key={r.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-800">{r.guidance?.title || r.topic} · {r.institution_type}</span>
                    <button
                      type="button"
                      onClick={async () => {
                        await apiFetch(`/student/reports/${r.id}`, { method: 'DELETE' });
                        loadAll();
                      }}
                      className="text-slate-400 hover:text-rose-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <pre className="whitespace-pre-wrap rounded-lg bg-white p-2.5 font-mono text-[11px] text-slate-700">{r.draft_complaint}</pre>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
