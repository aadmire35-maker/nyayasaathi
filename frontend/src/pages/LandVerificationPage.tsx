import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertOctagon,
  Building2,
  CheckCircle2,
  Download,
  GitBranch,
  Plus,
  RefreshCw,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import { apiFetch, downloadProtectedFile } from '../api';
import { DisclaimerBanner, EmptyState, PageHeader, StatusBadge } from '../components/Common';

const WORKFLOW_STEPS = [
  'Upload Docs', 'Identify', 'Extract', 'Compare', 'Official Check', 'Flag Risks', 'Advocate Review', 'Decision', 'Register', 'Mutation',
];

export function LandVerificationPage({ focusTab = 'overview' }: { focusTab?: 'overview' | 'risk' | 'gda' }) {
  const [searchParams] = useSearchParams();
  const [projects, setProjects] = useState<any[]>([]);
  const [selected, setSelected] = useState<any | null>(null);
  const [panelTab, setPanelTab] = useState<'overview' | 'timeline' | 'risk' | 'gda' | 'journey'>(
    focusTab === 'risk' ? 'risk' : focusTab === 'gda' ? 'gda' : 'overview'
  );
  const [showCreate, setShowCreate] = useState(false);

  // Create form
  const [form, setForm] = useState({
    title: '',
    property_type: 'agricultural',
    district: 'Kalaburagi',
    taluk: '',
    hobli: '',
    village: '',
    survey_number: '',
    surnoc: '',
    hissa_number: '',
    plot_number: '',
    khata_property_id: '',
    extent_text: '',
    seller_name: '',
    claimed_basis: '',
    proposed_value_inr: '',
    doc_period_years: '30',
  });

  // Ownership event form
  const [evForm, setEvForm] = useState({
    transferor_name: '',
    transferee_name: '',
    document_type: 'Sale Deed',
    registration_no: '',
    event_date: '',
    survey_number: '',
    extent_text: '',
    consideration_inr: '',
  });

  // GDA check form
  const [gdaForm, setGdaForm] = useState({
    layout_approval_no: '',
    layout_name: '',
    plot_number: '',
    survey_number: '',
    dimensions_text: '',
    boundaries_text: '',
    allotment_ref: '',
    conversion_ref: '',
    khata_ref: '',
  });

  const loadProjects = async (pickId?: string) => {
    const res = await apiFetch<{ projects: any[] }>('/land/projects');
    setProjects(res.projects);
    const idToLoad = pickId || searchParams.get('project') || selected?.id || res.projects[0]?.id;
    if (idToLoad) {
      const detail = await apiFetch<any>(`/land/projects/${idToLoad}`);
      setSelected(detail);
      setEvForm((prev) => ({ ...prev, survey_number: detail.survey_number || '', extent_text: detail.extent_text || '' }));
      setGdaForm((prev) => ({ ...prev, plot_number: detail.plot_number || '', survey_number: detail.survey_number || '' }));
    }
  };

  useEffect(() => {
    loadProjects().catch(() => {});
  }, []);

  useEffect(() => {
    setPanelTab(focusTab === 'risk' ? 'risk' : focusTab === 'gda' ? 'gda' : 'overview');
  }, [focusTab]);

  const createProject = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const created = await apiFetch<any>('/land/projects', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          proposed_value_inr: form.proposed_value_inr ? Number(form.proposed_value_inr) : null,
          doc_period_years: Number(form.doc_period_years) || 30,
        }),
      });
      setShowCreate(false);
      await loadProjects(created.id);
    } catch (err: any) {
      alert(err.message);
    }
  };

  const runAnalysis = async () => {
    if (!selected) return;
    const updated = await apiFetch<any>(`/land/projects/${selected.id}/analyze-risks`, { method: 'POST' });
    setSelected(updated);
    setPanelTab('risk');
  };

  const updateChecklist = async (itemId: string, status: string) => {
    await apiFetch(`/land/checklist/${itemId}`, { method: 'PATCH', body: JSON.stringify({ status }) });
    loadProjects(selected.id);
  };

  const addOwnershipEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    await apiFetch(`/land/projects/${selected.id}/ownership-events`, {
      method: 'POST',
      body: JSON.stringify({
        ...evForm,
        consideration_inr: evForm.consideration_inr ? Number(evForm.consideration_inr) : null,
      }),
    });
    setEvForm({
      transferor_name: '', transferee_name: '', document_type: 'Sale Deed', registration_no: '',
      event_date: '', survey_number: selected.survey_number || '', extent_text: selected.extent_text || '', consideration_inr: '',
    });
    loadProjects(selected.id);
  };

  const submitGdaCheck = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    await apiFetch(`/land/projects/${selected.id}/gda-check`, { method: 'POST', body: JSON.stringify(gdaForm) });
    loadProjects(selected.id);
  };

  const toggleJourney = async (order: number, status: string) => {
    if (!selected) return;
    await apiFetch(`/land/projects/${selected.id}/journey-step`, { method: 'POST', body: JSON.stringify({ order, status }) });
    loadProjects(selected.id);
  };

  const readiness = selected?.readiness;

  return (
    <div className="space-y-4">
      <PageHeader
        title={
          focusTab === 'risk'
            ? 'Multiple-Sale & Ownership Conflict Checker'
            : focusTab === 'gda'
            ? 'GDA – Gulbarga Development Authority Verification'
            : 'Karnataka Land Purchase & Legal Due Diligence'
        }
        subtitle="Guided property workspace: adaptive document checklist, title-chain timeline, conflict detection, GDA checks, and buyer journey."
        actions={
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-navy-800 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-900"
            >
              <Plus className="h-4 w-4" /> New Property File
            </button>
            {selected && (
              <>
                <button
                  type="button"
                  onClick={runAnalysis}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-rose-300 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-800 hover:bg-rose-100"
                >
                  <RefreshCw className="h-3.5 w-3.5" /> Run Conflict Check
                </button>
                <button
                  type="button"
                  onClick={() => downloadProtectedFile(`/land/projects/${selected.id}/report?format=html`, `nyayasaathi-land-report-${selected.id.slice(0, 8)}.html`)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Download className="h-3.5 w-3.5" /> Export Report
                </button>
              </>
            )}
          </div>
        }
      />

      {/* Visual workflow strip */}
      <div className="flex gap-1.5 overflow-x-auto rounded-2xl border border-slate-200 bg-white p-2.5 shadow-sm">
        {WORKFLOW_STEPS.map((st, idx) => (
          <div key={st} className="flex shrink-0 items-center gap-1.5">
            <span className="rounded-lg bg-navy-50 px-2.5 py-1 text-[11px] font-semibold text-navy-800">
              {idx + 1}. {st}
            </span>
            {idx < WORKFLOW_STEPS.length - 1 && <span className="text-slate-300">→</span>}
          </div>
        ))}
      </div>

      <DisclaimerBanner tone="amber" title="Transparent Title Policy">
        NyayaSaathi NEVER labels a property "100% safe", "fraud-free", or "guaranteed clear title". Revenue records (RTC/Khata), clean EC, and GDA layout approval are distinct from conclusive legal title. Always obtain an independent advocate's opinion.
      </DisclaimerBanner>

      {/* Project selector bar */}
      <div className="flex flex-wrap items-center gap-2">
        {projects.map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => loadProjects(p.id)}
            className={`rounded-xl border px-3 py-2 text-left text-xs transition ${
              selected?.id === p.id
                ? 'border-navy-700 bg-navy-800 text-white shadow-sm'
                : 'border-slate-200 bg-white text-slate-800 hover:border-navy-300'
            }`}
          >
            <div className="font-semibold">{p.title}</div>
            <div className={`text-[10px] ${selected?.id === p.id ? 'text-navy-200' : 'text-slate-500'}`}>
              {p.district} · Sy {p.survey_number || 'N/A'} · Checklist {p.readiness?.checklist_completion_pct || 0}%
            </div>
          </button>
        ))}
      </div>

      {!selected ? (
        <EmptyState
          icon={Building2}
          title="No property verification file yet"
          description="Create your first Karnataka land verification project (agricultural, converted, residential plot, GDA layout, apartment, or commercial)."
          action={
            <button type="button" onClick={() => setShowCreate(true)} className="rounded-xl bg-navy-800 px-4 py-2 text-xs font-semibold text-white">
              Start Land Verification
            </button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
          {/* LEFT PANEL: Property profile & adaptive checklist */}
          <div className="space-y-4 xl:col-span-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm text-xs space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-bold text-slate-900">Property Profile</h2>
                {selected.is_demo && <StatusBadge severity="amber">DEMO</StatusBadge>}
              </div>
              <div><span className="text-slate-500">Type:</span> <strong>{selected.property_type}</strong></div>
              <div><span className="text-slate-500">Location:</span> {selected.village || '—'}, {selected.taluk || '—'}, <strong>{selected.district}</strong></div>
              <div><span className="text-slate-500">Survey / Hissa:</span> <strong>{selected.survey_number || '—'} / {selected.hissa_number || '—'}</strong></div>
              <div><span className="text-slate-500">Plot / Khata:</span> {selected.plot_number || '—'} / {selected.khata_property_id || '—'}</div>
              <div><span className="text-slate-500">Extent:</span> {selected.extent_text || '—'}</div>
              <div><span className="text-slate-500">Proposed Seller:</span> <strong>{selected.seller_name || '—'}</strong></div>
              {selected.proposed_value_inr && (
                <div><span className="text-slate-500">Proposed Value:</span> ₹{Number(selected.proposed_value_inr).toLocaleString('en-IN')}</div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">Adaptive Checklist</h3>
                <span className="text-xs font-bold text-navy-800">{readiness?.checklist_completion_pct}%</span>
              </div>
              <div className="mb-3 h-2 overflow-hidden rounded-full bg-slate-100">
                <div className="h-full bg-navy-700 transition-all" style={{ width: `${readiness?.checklist_completion_pct || 0}%` }} />
              </div>
              <div className="max-h-96 space-y-2 overflow-y-auto pr-1">
                {(selected.checklist || []).map((c: any) => (
                  <div key={c.id} className="rounded-xl border border-slate-100 bg-slate-50 p-2.5 text-[11px]">
                    <div className="font-semibold text-slate-800">
                      {c.label} {!c.is_recommended && <span className="text-[9px] text-slate-400">(optional)</span>}
                    </div>
                    <div className="mt-0.5 text-[10px] text-slate-500">{c.reason}</div>
                    <select
                      value={c.status}
                      onChange={(e) => updateChecklist(c.id, e.target.value)}
                      className="mt-1.5 w-full rounded border border-slate-200 bg-white px-1.5 py-1 text-[10px]"
                    >
                      <option value="pending">Pending</option>
                      <option value="uploaded">Uploaded</option>
                      <option value="verified">Checked by Advocate/Official</option>
                      <option value="not_applicable">Not Applicable</option>
                    </select>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* CENTER PANEL: Multi-tab workspace */}
          <div className="space-y-4 xl:col-span-6">
            <div className="flex flex-wrap gap-1.5 rounded-2xl border border-slate-200 bg-white p-1.5 shadow-sm">
              {[
                { id: 'overview', label: 'Docs & Summary' },
                { id: 'timeline', label: 'Ownership Timeline' },
                { id: 'risk', label: `Conflict Checker (${selected.risk_flags?.length || 0})` },
                { id: 'gda', label: 'GDA Layout' },
                { id: 'journey', label: 'Buyer Journey' },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setPanelTab(t.id as any)}
                  className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                    panelTab === t.id ? 'bg-navy-800 text-white' : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {panelTab === 'overview' && (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
                <h3 className="text-sm font-bold text-slate-900">Linked Uploaded Documents ({selected.documents?.length || 0})</h3>
                {(selected.documents || []).length === 0 ? (
                  <p className="rounded-xl bg-slate-50 p-4 text-xs text-slate-500">
                    No files linked yet. Go to <strong>Upload & Identify Document</strong> and choose "{selected.title}" as the target project so checklist items auto-update.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {selected.documents.map((d: any) => (
                      <div key={d.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 p-3 text-xs">
                        <div>
                          <div className="font-semibold text-slate-800">{d.original_filename}</div>
                          <div className="text-[10px] text-slate-500">Type: {d.effective_doc_type} · SHA-256: {d.sha256_hash.slice(0, 14)}…</div>
                        </div>
                        <StatusBadge severity="amber">{d.verification_status}</StatusBadge>
                      </div>
                    ))}
                  </div>
                )}
                <div className="border-t border-slate-100 pt-3 text-xs text-slate-600">
                  <strong>Recorded Four-Side Boundaries:</strong>{' '}
                  N: {selected.boundaries_json?.north || '—'} · S: {selected.boundaries_json?.south || '—'} · E: {selected.boundaries_json?.east || '—'} · W: {selected.boundaries_json?.west || '—'}
                </div>
              </div>
            )}

            {panelTab === 'timeline' && (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
                <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <GitBranch className="h-4 w-4 text-navy-700" /> Chronological Ownership History / Title Chain
                </h3>
                <div className="space-y-3 border-l-2 border-navy-200 pl-4">
                  {(selected.ownership_events || []).map((e: any) => (
                    <div key={e.id} className="relative rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                      <span className={`absolute -left-[22px] top-4 h-3 w-3 rounded-full border-2 border-white ${e.verification_status === 'discrepancy_flagged' ? 'bg-rose-500' : 'bg-navy-600'}`} />
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="font-bold text-slate-900">
                            {e.transferor_name || 'Unknown'} → {e.transferee_name}
                          </div>
                          <div className="text-[11px] text-slate-600">
                            {e.document_type} · Date: {e.event_date || 'N/A'} · Reg: {e.registration_no || 'N/A'} · Sy: {e.survey_number || '—'} · Extent: {e.extent_text || '—'}
                          </div>
                          {e.discrepancy_note && <div className="mt-1 text-[11px] font-medium text-rose-700">{e.discrepancy_note}</div>}
                        </div>
                        <button
                          type="button"
                          onClick={async () => {
                            await apiFetch(`/land/ownership-events/${e.id}`, { method: 'DELETE' });
                            loadProjects(selected.id);
                          }}
                          className="text-slate-400 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>

                <form onSubmit={addOwnershipEvent} className="grid grid-cols-1 gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 sm:grid-cols-2">
                  <div className="sm:col-span-2 text-xs font-bold text-slate-700">Add Historical Deed / Transfer Event</div>
                  <input placeholder="Transferor (from)" value={evForm.transferor_name} onChange={(e) => setEvForm({ ...evForm, transferor_name: e.target.value })} className="rounded-lg border px-2.5 py-1.5 text-xs bg-white" />
                  <input required placeholder="Transferee (to)*" value={evForm.transferee_name} onChange={(e) => setEvForm({ ...evForm, transferee_name: e.target.value })} className="rounded-lg border px-2.5 py-1.5 text-xs bg-white" />
                  <input placeholder="Document type (Sale/Gift/Partition)" value={evForm.document_type} onChange={(e) => setEvForm({ ...evForm, document_type: e.target.value })} className="rounded-lg border px-2.5 py-1.5 text-xs bg-white" />
                  <input placeholder="Registration no." value={evForm.registration_no} onChange={(e) => setEvForm({ ...evForm, registration_no: e.target.value })} className="rounded-lg border px-2.5 py-1.5 text-xs bg-white" />
                  <input type="date" value={evForm.event_date} onChange={(e) => setEvForm({ ...evForm, event_date: e.target.value })} className="rounded-lg border px-2.5 py-1.5 text-xs bg-white" />
                  <input placeholder="Survey no." value={evForm.survey_number} onChange={(e) => setEvForm({ ...evForm, survey_number: e.target.value })} className="rounded-lg border px-2.5 py-1.5 text-xs bg-white" />
                  <input placeholder="Extent transferred" value={evForm.extent_text} onChange={(e) => setEvForm({ ...evForm, extent_text: e.target.value })} className="rounded-lg border px-2.5 py-1.5 text-xs bg-white" />
                  <button type="submit" className="rounded-lg bg-navy-800 px-3 py-1.5 text-xs font-semibold text-white">Add Timeline Event</button>
                </form>
              </div>
            )}

            {panelTab === 'risk' && (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <AlertOctagon className="h-4 w-4 text-rose-600" /> Multiple-Sale & Ownership Conflict Report
                  </h3>
                  <button type="button" onClick={runAnalysis} className="rounded-lg bg-navy-800 px-3 py-1 text-xs font-semibold text-white">
                    Re-run Analysis
                  </button>
                </div>
                <p className="text-[11px] text-slate-500">
                  Flags represent possible risks or missing links — NEVER a legal finding of fraud. Every flag cites its source.
                </p>
                {(selected.risk_flags || []).map((f: any) => (
                  <div
                    key={f.id}
                    className={`rounded-xl border-l-4 p-3.5 text-xs ${
                      f.severity === 'red'
                        ? 'border-l-rose-600 bg-rose-50/70'
                        : f.severity === 'amber'
                        ? 'border-l-amber-500 bg-amber-50/70'
                        : f.severity === 'green'
                        ? 'border-l-emerald-600 bg-emerald-50/70'
                        : 'border-l-slate-400 bg-slate-50'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-bold text-slate-900">{f.title}</span>
                      <StatusBadge severity={f.severity}>{f.status_label}</StatusBadge>
                    </div>
                    <p className="mt-1.5 text-slate-700">{f.explanation}</p>
                    {f.source_docs?.length > 0 && (
                      <div className="mt-1 text-[10px] text-slate-500"><strong>Sources:</strong> {f.source_docs.join(', ')}</div>
                    )}
                    <div className="mt-1.5 text-[11px] font-medium text-navy-900"><strong>Next Step:</strong> {f.recommended_action}</div>
                  </div>
                ))}
              </div>
            )}

            {panelTab === 'gda' && (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
                <h3 className="text-sm font-bold text-slate-900">GDA (Gulbarga Development Authority) Verification</h3>
                <DisclaimerBanner tone="info" title="Key Distinction">
                  Layout Approval ≠ Land Conversion ≠ Plot Allotment ≠ Sale Deed Registration ≠ Khata ≠ Legal Title ≠ Building Permission. GDA approval alone does NOT prove clear ownership.
                </DisclaimerBanner>
                <form onSubmit={submitGdaCheck} className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <input placeholder="GDA Layout Approval No." value={gdaForm.layout_approval_no} onChange={(e) => setGdaForm({ ...gdaForm, layout_approval_no: e.target.value })} className="rounded-lg border px-2.5 py-2 text-xs" />
                  <input placeholder="Layout Name" value={gdaForm.layout_name} onChange={(e) => setGdaForm({ ...gdaForm, layout_name: e.target.value })} className="rounded-lg border px-2.5 py-2 text-xs" />
                  <input placeholder="Plot Number" value={gdaForm.plot_number} onChange={(e) => setGdaForm({ ...gdaForm, plot_number: e.target.value })} className="rounded-lg border px-2.5 py-2 text-xs" />
                  <input placeholder="Survey Number" value={gdaForm.survey_number} onChange={(e) => setGdaForm({ ...gdaForm, survey_number: e.target.value })} className="rounded-lg border px-2.5 py-2 text-xs" />
                  <input placeholder="Dimensions (e.g., 40 x 60 ft)" value={gdaForm.dimensions_text} onChange={(e) => setGdaForm({ ...gdaForm, dimensions_text: e.target.value })} className="rounded-lg border px-2.5 py-2 text-xs" />
                  <input placeholder="Allotment / Possession Ref" value={gdaForm.allotment_ref} onChange={(e) => setGdaForm({ ...gdaForm, allotment_ref: e.target.value })} className="rounded-lg border px-2.5 py-2 text-xs" />
                  <input placeholder="Land Conversion Order Ref" value={gdaForm.conversion_ref} onChange={(e) => setGdaForm({ ...gdaForm, conversion_ref: e.target.value })} className="rounded-lg border px-2.5 py-2 text-xs" />
                  <input placeholder="Khata / PID Ref" value={gdaForm.khata_ref} onChange={(e) => setGdaForm({ ...gdaForm, khata_ref: e.target.value })} className="rounded-lg border px-2.5 py-2 text-xs" />
                  <button type="submit" className="sm:col-span-2 rounded-xl bg-navy-800 py-2 text-xs font-semibold text-white">
                    Compare GDA Details Against Project File
                  </button>
                </form>
                {(selected.gda_checks || []).map((g: any) => (
                  <div key={g.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                    <div className="font-bold text-slate-800">GDA Check: {g.layout_name || g.layout_approval_no || 'Recorded Entry'}</div>
                    <ul className="list-disc pl-4 text-slate-700">
                      {(g.comparison_notes || []).map((n: string) => <li key={n}>{n}</li>)}
                    </ul>
                  </div>
                ))}
              </div>
            )}

            {panelTab === 'journey' && (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
                <h3 className="text-sm font-bold text-slate-900">Complete Karnataka Land Purchase Journey</h3>
                <p className="text-xs text-slate-500">Note: Stamp duty, registration charges, and tax/TDS rules depend on current official notifications — no fixed universal rate is assumed here.</p>
                <div className="space-y-2">
                  {(selected.journey || []).map((step: any) => (
                    <div key={step.order} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-3 py-2 text-xs">
                      <div className="flex items-center gap-2">
                        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-navy-100 text-[10px] font-bold text-navy-800">{step.order}</span>
                        <div>
                          <span className="font-medium text-slate-800">{step.title}</span>
                          <span className="ml-2 text-[10px] uppercase text-slate-400">({step.stage})</span>
                        </div>
                      </div>
                      <select
                        value={step.status}
                        onChange={(e) => toggleJourney(step.order, e.target.value)}
                        className="rounded border border-slate-200 bg-white px-2 py-1 text-[10px]"
                      >
                        <option value="pending">Pending</option>
                        <option value="completed">Completed</option>
                        <option value="advocate_review">Advocate Review</option>
                      </select>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* RIGHT PANEL: Transparent status summary */}
          <div className="space-y-4 xl:col-span-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">Status Summary</h3>
              <div className={`rounded-xl p-3 text-xs font-semibold ${
                readiness?.overall_status === 'red' ? 'bg-rose-50 text-rose-900 border border-rose-200' :
                readiness?.overall_status === 'amber' ? 'bg-amber-50 text-amber-900 border border-amber-200' :
                'bg-slate-100 text-slate-800'
              }`}>
                <div className="flex items-center gap-1.5">
                  {readiness?.overall_status === 'red' ? <ShieldAlert className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
                  {readiness?.overall_label}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-center text-xs">
                <div className="rounded-xl bg-rose-50 p-2"><div className="text-lg font-bold text-rose-700">{readiness?.counts?.red || 0}</div><div className="text-[10px] text-rose-800">Red Flags</div></div>
                <div className="rounded-xl bg-amber-50 p-2"><div className="text-lg font-bold text-amber-700">{readiness?.counts?.amber || 0}</div><div className="text-[10px] text-amber-800">Amber Review</div></div>
                <div className="rounded-xl bg-emerald-50 p-2"><div className="text-lg font-bold text-emerald-700">{readiness?.counts?.green || 0}</div><div className="text-[10px] text-emerald-800">Green Consistent</div></div>
                <div className="rounded-xl bg-slate-100 p-2"><div className="text-lg font-bold text-slate-700">{readiness?.counts?.grey || 0}</div><div className="text-[10px] text-slate-600">Grey Unchecked</div></div>
              </div>
              <p className="text-[10px] leading-relaxed text-slate-500">{readiness?.disclaimer}</p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm text-xs space-y-2">
              <h3 className="font-bold text-slate-900">Advocate Review Questions</h3>
              <ul className="list-disc space-y-1 pl-4 text-slate-600">
                <li>Is the 30+ year title chain unbroken with certified copies?</li>
                <li>Do RTC Col. 9/11, MR, and EC align with the seller's authority?</li>
                <li>Are all co-owners/heirs joining the deed?</li>
                <li>Is any POA valid, registered, and unrevoked?</li>
                <li>Are acquisition, litigation, and survey boundaries verified officially?</li>
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* Create project modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form onSubmit={createProject} className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900">Start Land Verification Project</h2>
              <button type="button" onClick={() => setShowCreate(false)} className="text-xs text-slate-500 underline">Cancel</button>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 text-xs">
              <input required placeholder="Project Title*" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="sm:col-span-2 rounded-lg border px-3 py-2" />
              <select value={form.property_type} onChange={(e) => setForm({ ...form, property_type: e.target.value })} className="rounded-lg border px-3 py-2">
                <option value="agricultural">Agricultural Land</option>
                <option value="converted">Converted Land (DC Sec 95)</option>
                <option value="residential_plot">Residential Plot</option>
                <option value="gda_layout">GDA Layout Plot</option>
                <option value="apartment">Apartment / Building</option>
                <option value="commercial">Commercial Property</option>
                <option value="other">Other Property</option>
              </select>
              <input required placeholder="District*" value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Taluk" value={form.taluk} onChange={(e) => setForm({ ...form, taluk: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Hobli" value={form.hobli} onChange={(e) => setForm({ ...form, hobli: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Village" value={form.village} onChange={(e) => setForm({ ...form, village: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Survey Number" value={form.survey_number} onChange={(e) => setForm({ ...form, survey_number: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Surnoc" value={form.surnoc} onChange={(e) => setForm({ ...form, surnoc: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Hissa Number" value={form.hissa_number} onChange={(e) => setForm({ ...form, hissa_number: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Plot Number (if layout)" value={form.plot_number} onChange={(e) => setForm({ ...form, plot_number: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Khata / Property ID" value={form.khata_property_id} onChange={(e) => setForm({ ...form, khata_property_id: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Property Extent (e.g., 2400 sq.ft / 2 acres)" value={form.extent_text} onChange={(e) => setForm({ ...form, extent_text: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Seller Name" value={form.seller_name} onChange={(e) => setForm({ ...form, seller_name: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input placeholder="Claimed Ownership Basis (Sale/Inheritance)" value={form.claimed_basis} onChange={(e) => setForm({ ...form, claimed_basis: e.target.value })} className="rounded-lg border px-3 py-2" />
              <input type="number" placeholder="Proposed Value (INR)" value={form.proposed_value_inr} onChange={(e) => setForm({ ...form, proposed_value_inr: e.target.value })} className="rounded-lg border px-3 py-2" />
            </div>
            <button type="submit" className="w-full rounded-xl bg-navy-800 py-2.5 text-sm font-semibold text-white">Create Verification File</button>
          </form>
        </div>
      )}
    </div>
  );
}
