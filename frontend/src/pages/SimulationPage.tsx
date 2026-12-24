import React, { useEffect, useState } from 'react';
import { Play, Scale } from 'lucide-react';
import { apiFetch } from '../api';
import { DisclaimerBanner, PageHeader, StatusBadge } from '../components/Common';

export function SimulationPage() {
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('property_dispute');
  const [facts, setFacts] = useState('');
  const [evidence, setEvidence] = useState('');
  const [active, setActive] = useState<any | null>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);

  const loadHistory = () => {
    apiFetch<any>('/simulation/sessions').then((r) => setHistory(r.sessions || [])).catch(() => {});
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const runSim = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiFetch<any>('/simulation/run', {
        method: 'POST',
        body: JSON.stringify({ title, category, facts_text: facts, evidence_notes: evidence }),
      });
      setActive(res);
      loadHistory();
    } catch (err: any) {
      alert(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Educational Courtroom Simulation Room"
        subtitle="Explore how arguments, counterarguments, legal research, and evidence interact across 6 neutral learning roles."
      />
      <DisclaimerBanner tone="danger" title="Simulation Only">
        This is an educational tool only. It NEVER acts as a real court, issues a judgment, or declares any real person guilty.
      </DisclaimerBanner>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-5">
          <form onSubmit={runSim} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs">
            <h2 className="text-sm font-bold text-slate-900">Submit Hypothetical Case</h2>
            <input required placeholder="Case title (e.g., Duplicate sale agreement dispute)" value={title} onChange={(e) => setTitle(e.target.value)} className="w-full rounded-lg border px-3 py-2" />
            <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full rounded-lg border px-3 py-2">
              <option value="property_dispute">Property Dispute</option>
              <option value="fraud">Fraud / Cheating</option>
              <option value="theft">Theft vs Robbery</option>
              <option value="assault">Hurt / Assault</option>
              <option value="defamation">Defamation</option>
              <option value="cybercrime">Cybercrime</option>
              <option value="student">Student Rights / Ragging</option>
            </select>
            <textarea required minLength={15} rows={4} placeholder="Describe the hypothetical facts neutrally..." value={facts} onChange={(e) => setFacts(e.target.value)} className="w-full rounded-lg border p-3" />
            <textarea rows={2} placeholder="Evidence available (e.g., agreement, messages, witnesses)" value={evidence} onChange={(e) => setEvidence(e.target.value)} className="w-full rounded-lg border p-2.5" />
            <button type="submit" disabled={busy} className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-navy-800 py-2.5 text-sm font-semibold text-white">
              <Play className="h-4 w-4" /> {busy ? 'Simulating...' : 'Run 6-Role Educational Simulation'}
            </button>
          </form>

          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="mb-2 text-xs font-bold uppercase text-slate-500">Previous Simulations ({history.length})</h3>
            <div className="space-y-1.5 text-xs">
              {history.map((h) => (
                <button key={h.id} type="button" onClick={() => setActive(h)} className="w-full rounded-lg border border-slate-100 bg-slate-50 p-2 text-left hover:bg-slate-100">
                  <div className="font-semibold text-slate-800">{h.title}</div>
                  <div className="text-[10px] text-slate-500">{h.category}</div>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="lg:col-span-7">
          {!active ? (
            <div className="flex h-full min-h-[300px] flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
              <Scale className="mb-2 h-8 w-8 text-slate-400" />
              <h3 className="text-sm font-bold text-slate-700">Enter a hypothetical scenario to view all 6 roles</h3>
              <p className="mt-1 text-xs text-slate-500">Citizen/Applicant · Side A · Side B · Research Assistant · Evidence Reviewer · Judicial Learning Assistant</p>
            </div>
          ) : (
            <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold text-slate-900">{active.title}</h2>
                <StatusBadge severity="red">EDUCATIONAL ONLY</StatusBadge>
              </div>
              <div className="rounded-xl bg-slate-50 p-3 text-xs">
                <div className="font-bold text-slate-800 mb-1">Legal Issues Identified</div>
                <ul className="list-disc pl-4 space-y-0.5 text-slate-700">
                  {(active.analysis?.issues_identified || []).map((i: string) => <li key={i}>{i}</li>)}
                </ul>
              </div>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {Object.values(active.analysis?.roles || {}).map((role: any) => (
                  <div key={role.label} className="rounded-xl border border-slate-200 p-3.5 text-xs">
                    <div className="mb-1.5 font-bold text-navy-900">{role.label}</div>
                    <p className="whitespace-pre-line text-slate-700">{role.output}</p>
                  </div>
                ))}
              </div>
              <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-900">
                <strong>Neutral Learning Summary:</strong> {active.analysis?.neutral_summary}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
