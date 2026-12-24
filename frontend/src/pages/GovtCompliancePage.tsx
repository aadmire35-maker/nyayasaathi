import React, { useEffect, useState } from 'react';
import { CheckCircle2, FileUp, ShieldCheck } from 'lucide-react';
import { apiFetch } from '../api';
import { useAuth } from '../AuthContext';
import { DisclaimerBanner, PageHeader, StatCard, StatusBadge } from '../components/Common';

export function GovtCompliancePage() {
  const { user, hasGovtAccess } = useAuth();
  const [dash, setDash] = useState<any>(null);
  const [orders, setOrders] = useState<any[]>([]);
  const [error, setError] = useState('');

  const [authority, setAuthority] = useState('Bangalore Development Authority (BDA)');
  const [courtName, setCourtName] = useState('High Court of Karnataka');
  const [caseNo, setCaseNo] = useState('');
  const [orderText, setOrderText] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [noteInput, setNoteInput] = useState<Record<string, string>>({});

  const loadAll = async () => {
    try {
      const [dRes, oRes] = await Promise.all([
        apiFetch<any>('/govt-compliance/dashboard'),
        apiFetch<any>('/govt-compliance/orders'),
      ]);
      setDash(dRes);
      setOrders(oRes.orders || []);
      setError('');
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  if (!hasGovtAccess || error) {
    return (
      <div className="space-y-4">
        <PageHeader title="Restricted Government Compliance Workspace" />
        <DisclaimerBanner tone="danger" title="Access Denied (RBAC Enforced)">
          {error || `Your role (${user?.role}) is NOT authorized to view government court-order compliance records.`}
        </DisclaimerBanner>
      </div>
    );
  }

  const uploadOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    const fd = new FormData();
    fd.append('authority_name', authority);
    fd.append('court_name', courtName);
    fd.append('case_number', caseNo);
    if (orderText) fd.append('order_text', orderText);
    if (file) fd.append('file', file);
    try {
      const res = await apiFetch<any>('/govt-compliance/orders', { method: 'POST', body: fd });
      setCaseNo(''); setOrderText(''); setFile(null);
      await loadAll();
      alert(`Court order saved. Extracted ${res.obligations_extracted} candidate obligation(s) for human legal verification.`);
    } catch (err: any) {
      alert(err.message);
    }
  };

  const verifyObl = async (obId: string) => {
    try {
      await apiFetch(`/govt-compliance/obligations/${obId}/verify`, {
        method: 'POST',
        body: JSON.stringify({ compliance_status: 'in_progress', risk_level: 'amber' }),
      });
      loadAll();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const addEvidence = async (obId: string, mark_status?: string) => {
    const txt = (noteInput[obId] || '').trim();
    if (!txt) return;
    try {
      await apiFetch(`/govt-compliance/obligations/${obId}/evidence`, {
        method: 'POST',
        body: JSON.stringify({ evidence_note: txt, mark_status }),
      });
      setNoteInput((p) => ({ ...p, [obId]: '' }));
      loadAll();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const st = dash?.stats || {};

  return (
    <div className="space-y-5">
      <PageHeader
        title="BDA / Government Court-Order Compliance Monitoring"
        subtitle="Separate authorized workspace with clause-level source citations, human legal verification, department tracking, and audit logs."
      />

      <DisclaimerBanner tone="info" title="Complementary System Notice">
        This workspace complements existing official systems such as <strong>LIMBS</strong> and <strong>eCourts</strong>. Production deployment requires written government authorization, security review, and MFA.
      </DisclaimerBanner>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <StatCard label="Court Orders" value={st.total_orders ?? 0} icon={ShieldCheck} />
        <StatCard label="Obligations" value={st.total_obligations ?? 0} icon={ShieldCheck} accent="bg-sky-50 text-sky-700" />
        <StatCard label="Pending Verify" value={st.pending_verification ?? 0} icon={ShieldCheck} accent="bg-amber-50 text-amber-700" />
        <StatCard label="In Progress" value={st.in_progress ?? 0} icon={ShieldCheck} accent="bg-indigo-50 text-indigo-700" />
        <StatCard label="Compliant Verified" value={st.compliant_verified ?? 0} icon={CheckCircle2} accent="bg-emerald-50 text-emerald-700" />
        <StatCard label="High Risk" value={st.high_risk ?? 0} icon={ShieldCheck} accent="bg-rose-50 text-rose-700" />
      </div>

      {(user?.role === 'govt_legal_officer' || user?.role === 'admin') && (
        <form onSubmit={uploadOrder} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <FileUp className="h-4 w-4 text-navy-700" /> Upload Court Order & Extract Operative Directions
          </h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <input required placeholder="Authority Name" value={authority} onChange={(e) => setAuthority(e.target.value)} className="rounded-lg border px-3 py-2" />
            <input required placeholder="Court Name" value={courtName} onChange={(e) => setCourtName(e.target.value)} className="rounded-lg border px-3 py-2" />
            <input required placeholder="Case Number (e.g., WP 1234/2026)" value={caseNo} onChange={(e) => setCaseNo(e.target.value)} className="rounded-lg border px-3 py-2" />
          </div>
          <textarea
            rows={3}
            placeholder="Paste order text (or upload PDF) containing operative paragraphs (e.g., 'The authority is directed to consider and submit compliance report within 6 weeks.')"
            value={orderText}
            onChange={(e) => setOrderText(e.target.value)}
            className="w-full rounded-lg border p-2.5"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <input type="file" accept=".pdf,.txt" onChange={(e) => setFile(e.target.files?.[0] || null)} />
            <button type="submit" className="rounded-xl bg-navy-800 px-4 py-2 font-semibold text-white">Ingest & Extract Obligations</button>
          </div>
        </form>
      )}

      <div className="space-y-4">
        {orders.map((ord) => (
          <div key={ord.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-base font-bold text-slate-900">{ord.case_number} — {ord.authority_name}</h3>
                  {ord.is_demo && <StatusBadge severity="amber">DEMO / ILLUSTRATIVE</StatusBadge>}
                </div>
                <div className="text-xs text-slate-500">{ord.court_name} · Order Date: {ord.order_date || 'N/A'}</div>
              </div>
              <StatusBadge severity="navy">{ord.status}</StatusBadge>
            </div>

            <div className="space-y-3">
              {(ord.obligations || []).map((ob: any) => (
                <div key={ob.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">Page {ob.page_number} · {ob.paragraph_ref} — {ob.proposed_dept}</span>
                    <div className="flex flex-wrap gap-1.5">
                      <StatusBadge severity={ob.risk_level}>{ob.risk_level.toUpperCase()} RISK</StatusBadge>
                      <StatusBadge severity={ob.compliance_status === 'compliant_verified' ? 'green' : 'amber'}>{ob.compliance_status}</StatusBadge>
                    </div>
                  </div>
                  <div className="rounded-lg bg-white p-2.5 border-l-2 border-navy-500 italic text-slate-700">
                    <strong>Source Order Excerpt:</strong> "{ob.source_excerpt}"
                  </div>
                  <div className="text-[11px] text-slate-600"><strong>Explainable AI reason:</strong> {ob.extraction_reason}</div>
                  {ob.legal_verified_by && (
                    <div className="text-[11px] text-emerald-700"><strong>Legally verified by:</strong> {ob.legal_verified_by}</div>
                  )}

                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    {(user?.role === 'govt_legal_officer' || user?.role === 'admin') && ob.compliance_status === 'pending_verification' && (
                      <button type="button" onClick={() => verifyObl(ob.id)} className="rounded-lg bg-navy-800 px-3 py-1 font-semibold text-white">
                        Legal Verify & Assign
                      </button>
                    )}
                    {(user?.role === 'govt_dept_officer' || user?.role === 'govt_legal_officer' || user?.role === 'admin') && (
                      <div className="flex flex-1 flex-wrap gap-2 min-w-[260px]">
                        <input
                          placeholder="Record compliance evidence / action taken..."
                          value={noteInput[ob.id] || ''}
                          onChange={(e) => setNoteInput((p) => ({ ...p, [ob.id]: e.target.value }))}
                          className="flex-1 rounded-lg border bg-white px-2.5 py-1 text-xs"
                        />
                        <button type="button" onClick={() => addEvidence(ob.id, 'submitted_for_review')} className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 font-medium">
                          Log Evidence
                        </button>
                        {(user?.role === 'govt_legal_officer' || user?.role === 'admin') && (
                          <button type="button" onClick={() => addEvidence(ob.id, 'compliant_verified')} className="rounded-lg bg-emerald-700 px-2.5 py-1 font-semibold text-white">
                            Verify Compliant
                          </button>
                        )}
                      </div>
                    )}
                  </div>

                  {ob.evidence_notes?.length > 0 && (
                    <div className="space-y-1 border-t border-slate-200 pt-2">
                      {ob.evidence_notes.map((en: any, i: number) => (
                        <div key={i} className="text-[11px] text-slate-600">• <strong>{en.by}:</strong> {en.note}</div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
