import React, { useEffect, useState } from 'react';
import { Briefcase, Download, Plus, ShieldAlert, Upload } from 'lucide-react';
import { apiFetch, downloadProtectedFile } from '../api';
import { DisclaimerBanner, EmptyState, PageHeader, StatusBadge } from '../components/Common';

export function CasesEvidencePage() {
  const [cases, setCases] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [selected, setSelected] = useState<any | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  const [form, setForm] = useState({ title: '', category: 'property_dispute', incident_date: '', district: 'Bengaluru Urban', summary: '', is_confidential: false });
  const [evTitle, setEvTitle] = useState('');
  const [evType, setEvType] = useState('photo');
  const [evSource, setEvSource] = useState('');
  const [evDate, setEvDate] = useState('');
  const [evNotes, setEvNotes] = useState('');
  const [evFile, setEvFile] = useState<File | null>(null);

  const [tlDate, setTlDate] = useState('');
  const [tlTitle, setTlTitle] = useState('');

  const loadCases = async (pickId?: string) => {
    const res = await apiFetch<any>('/cases');
    setCases(res.cases || []);
    setCategories(res.categories || []);
    const target = pickId || selected?.id || res.cases?.[0]?.id;
    if (target) {
      const det = await apiFetch<any>(`/cases/${target}`);
      setSelected(det);
    }
  };

  useEffect(() => {
    loadCases().catch(() => {});
  }, []);

  const createCase = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch<any>('/cases', { method: 'POST', body: JSON.stringify(form) });
    setShowCreate(false);
    setForm({ title: '', category: 'property_dispute', incident_date: '', district: 'Bengaluru Urban', summary: '', is_confidential: false });
    loadCases(res.id);
  };

  const uploadEvidence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !evTitle.trim()) return;
    const fd = new FormData();
    fd.append('title', evTitle);
    fd.append('evidence_type', evType);
    if (evSource) fd.append('source_description', evSource);
    if (evDate) fd.append('event_date', evDate);
    if (evNotes) fd.append('user_notes', evNotes);
    if (evFile) fd.append('file', evFile);
    await apiFetch(`/cases/${selected.id}/evidence`, { method: 'POST', body: fd });
    setEvTitle(''); setEvSource(''); setEvDate(''); setEvNotes(''); setEvFile(null);
    loadCases(selected.id);
  };

  const addTimeline = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !tlTitle || !tlDate) return;
    await apiFetch(`/cases/${selected.id}/timeline`, { method: 'POST', body: JSON.stringify({ event_date: tlDate, title: tlTitle }) });
    setTlDate(''); setTlTitle('');
    loadCases(selected.id);
  };

  const exportIndex = async () => {
    if (!selected) return;
    const idx = await apiFetch<any>(`/cases/${selected.id}/evidence-index`);
    const blob = new Blob([JSON.stringify(idx, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `evidence-index-${selected.id.slice(0, 8)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Case Preparation & Evidence Vault"
        subtitle="16 incident categories with tailored checklists, safety reminders, SHA-256 immutable evidence hashing, and access history."
        actions={
          <button type="button" onClick={() => setShowCreate(true)} className="inline-flex items-center gap-1.5 rounded-xl bg-navy-800 px-3.5 py-2 text-xs font-semibold text-white">
            <Plus className="h-4 w-4" /> Start a New Case
          </button>
        }
      />

      <DisclaimerBanner tone="danger" title="Safety Priority">
        For sexual violence, serious injury, robbery, or immediate threats: call <strong>112</strong> / seek medical care FIRST. Evidence collection must NEVER delay urgent care. Original files are stored unmodified.
      </DisclaimerBanner>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm lg:col-span-3 space-y-1.5">
          <div className="px-1 text-xs font-bold uppercase tracking-wider text-slate-500">My Cases ({cases.length})</div>
          {cases.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => loadCases(c.id)}
              className={`w-full rounded-xl border p-2.5 text-left text-xs transition ${
                selected?.id === c.id ? 'border-navy-700 bg-navy-50' : 'border-slate-100 hover:bg-slate-50'
              }`}
            >
              <div className="font-semibold text-slate-900">{c.title}</div>
              <div className="mt-0.5 text-[10px] text-slate-500">{c.category_label} · {c.evidence_count} evidence item(s)</div>
            </button>
          ))}
          {cases.length === 0 && <p className="py-6 text-center text-xs text-slate-400">No cases yet.</p>}
        </div>

        <div className="lg:col-span-9">
          {!selected ? (
            <EmptyState
              icon={Briefcase}
              title="Start a case workspace"
              description="Select an incident category (theft, property dispute, cybercrime, fraud, assault, domestic violence, etc.) to get a structured evidence checklist."
              action={<button type="button" onClick={() => setShowCreate(true)} className="rounded-xl bg-navy-800 px-4 py-2 text-xs font-semibold text-white">Create Case</button>}
            />
          ) : (
            <div className="space-y-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold text-slate-900">{selected.title}</h2>
                    <div className="mt-1 flex flex-wrap gap-2">
                      <StatusBadge severity="navy">{selected.template?.label}</StatusBadge>
                      {selected.is_confidential && <StatusBadge severity="red">Confidential</StatusBadge>}
                      {selected.district && <StatusBadge severity="grey">{selected.district}</StatusBadge>}
                    </div>
                  </div>
                  <button type="button" onClick={exportIndex} className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50">
                    <Download className="h-3.5 w-3.5" /> Export Evidence Index
                  </button>
                </div>

                {selected.safety_note && (
                  <div className="flex items-start gap-2 rounded-xl bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900">
                    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                    <div><strong>Safety & Caution:</strong> {selected.safety_note}</div>
                  </div>
                )}

                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 text-xs">
                  <div className="rounded-xl bg-slate-50 p-3 border border-slate-100">
                    <div className="font-bold text-slate-800 mb-1">Complaint Route & Possible Laws</div>
                    <p><strong>Authority:</strong> {selected.template?.authority}</p>
                    <p className="mt-1"><strong>Route:</strong> {selected.template?.route}</p>
                    <p className="mt-1"><strong>Potential Laws:</strong> {(selected.template?.laws || []).join(', ')}</p>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3 border border-slate-100">
                    <div className="font-bold text-slate-800 mb-1">Preserve vs Avoid</div>
                    <p className="text-emerald-800"><strong>Preserve:</strong> {selected.template?.preserve}</p>
                    <p className="mt-1 text-rose-800"><strong>Avoid:</strong> {selected.template?.avoid}</p>
                  </div>
                </div>
              </div>

              {/* Add evidence + Vault */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <form onSubmit={uploadEvidence} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-2.5 text-xs">
                  <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
                    <Upload className="h-4 w-4 text-navy-700" /> Add to Immutable Evidence Vault
                  </h3>
                  <input required placeholder="Evidence title*" value={evTitle} onChange={(e) => setEvTitle(e.target.value)} className="w-full rounded-lg border px-2.5 py-2" />
                  <div className="grid grid-cols-2 gap-2">
                    <select value={evType} onChange={(e) => setEvType(e.target.value)} className="rounded-lg border px-2 py-2">
                      <option value="photo">Photograph</option>
                      <option value="video">Video</option>
                      <option value="message_email">Messages / Email</option>
                      <option value="receipt">Receipt / Bank UTR</option>
                      <option value="medical">Medical Record</option>
                      <option value="police_ack">Police Acknowledgement</option>
                      <option value="witness">Witness Details</option>
                      <option value="legal_notice">Agreement / Legal Notice</option>
                      <option value="original_doc">Original Document</option>
                    </select>
                    <input type="date" value={evDate} onChange={(e) => setEvDate(e.target.value)} className="rounded-lg border px-2 py-2" />
                  </div>
                  <input placeholder="Source description (where/how obtained)" value={evSource} onChange={(e) => setEvSource(e.target.value)} className="w-full rounded-lg border px-2.5 py-2" />
                  <textarea rows={2} placeholder="Notes / context" value={evNotes} onChange={(e) => setEvNotes(e.target.value)} className="w-full rounded-lg border px-2.5 py-2" />
                  <input type="file" onChange={(e) => setEvFile(e.target.files?.[0] || null)} className="w-full text-[11px]" />
                  <button type="submit" className="w-full rounded-xl bg-navy-800 py-2 font-semibold text-white">Save Evidence (SHA-256 Hash)</button>
                </form>

                <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-2.5 text-xs">
                  <h3 className="text-sm font-bold text-slate-900">Case Timeline</h3>
                  <div className="max-h-40 space-y-1.5 overflow-y-auto">
                    {(selected.timeline || []).map((t: any) => (
                      <div key={t.id} className="rounded-lg bg-slate-50 p-2 border border-slate-100">
                        <span className="font-mono text-[10px] text-navy-700">{t.event_date}</span> — <strong>{t.title}</strong>
                      </div>
                    ))}
                  </div>
                  <form onSubmit={addTimeline} className="flex gap-2">
                    <input required type="date" value={tlDate} onChange={(e) => setTlDate(e.target.value)} className="rounded-lg border px-2 py-1.5 text-[11px]" />
                    <input required placeholder="Event title" value={tlTitle} onChange={(e) => setTlTitle(e.target.value)} className="flex-1 rounded-lg border px-2 py-1.5 text-[11px]" />
                    <button type="submit" className="rounded-lg bg-navy-800 px-3 py-1.5 font-semibold text-white">Add</button>
                  </form>
                </div>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <h3 className="mb-3 text-sm font-bold text-slate-900">Preserved Evidence Items ({selected.evidence?.length || 0})</h3>
                <div className="space-y-2">
                  {(selected.evidence || []).map((e: any) => (
                    <div key={e.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="font-bold text-slate-900">{e.title}</span>{' '}
                          <StatusBadge severity="navy">{e.evidence_type}</StatusBadge>
                          <div className="mt-0.5 text-[10px] text-slate-500">Event Date: {e.event_date || 'N/A'} · Source: {e.source_description || '—'}</div>
                          {e.sha256_hash && <div className="mt-0.5 font-mono text-[10px] text-slate-500 break-all">SHA-256: {e.sha256_hash}</div>}
                        </div>
                        {e.original_filename && (
                          <button
                            type="button"
                            onClick={() => downloadProtectedFile(`/cases/${selected.id}/evidence/${e.id}/file`, e.original_filename)}
                            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium"
                          >
                            Download Original
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                  {(selected.evidence || []).length === 0 && <p className="text-xs text-slate-400">No evidence uploaded yet.</p>}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form onSubmit={createCase} className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900">Start a New Case Workspace</h2>
              <button type="button" onClick={() => setShowCreate(false)} className="text-slate-500 underline">Cancel</button>
            </div>
            <input required placeholder="Case Title*" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="w-full rounded-lg border px-3 py-2" />
            <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="w-full rounded-lg border px-3 py-2">
              {categories.map((cat) => <option key={cat.code} value={cat.code}>{cat.label}</option>)}
            </select>
            <div className="grid grid-cols-2 gap-2">
              <input type="date" value={form.incident_date} onChange={(e) => setForm({ ...form, incident_date: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="District" value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })} className="rounded-lg border px-3 py-2" />
            </div>
            <textarea rows={3} placeholder="Brief neutral summary of stated facts" value={form.summary} onChange={(e) => setForm({ ...form, summary: e.target.value })} className="w-full rounded-lg border px-3 py-2" />
            <label className="flex items-center gap-2"><input type="checkbox" checked={form.is_confidential} onChange={(e) => setForm({ ...form, is_confidential: e.target.checked })} /> Mark as extra confidential</label>
            <button type="submit" className="w-full rounded-xl bg-navy-800 py-2.5 text-sm font-semibold text-white">Create Case</button>
          </form>
        </div>
      )}
    </div>
  );
}
