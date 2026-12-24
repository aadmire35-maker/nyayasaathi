import React, { useEffect, useState } from 'react';
import { Bookmark, ExternalLink, Search, ShieldHalf } from 'lucide-react';
import { apiFetch } from '../api';
import { useAuth } from '../AuthContext';
import { DisclaimerBanner, PageHeader, StatusBadge } from '../components/Common';

export function LawsConstitutionPage({ mode = 'laws' }: { mode?: 'laws' | 'constitution' }) {
  const { lang } = useAuth();
  const [laws, setLaws] = useState<any[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [acts, setActs] = useState<string[]>([]);
  const [comparisons, setComparisons] = useState<any[]>([]);
  const [topics, setTopics] = useState<any[]>([]);
  const [q, setQ] = useState('');
  const [actFilter, setActFilter] = useState('');
  const [catFilter, setCatFilter] = useState('');
  const [tab, setTab] = useState<'laws' | 'compare'>('laws');

  const fetchLaws = async () => {
    const params = new URLSearchParams();
    if (q.trim()) params.set('q', q.trim());
    if (actFilter) params.set('act', actFilter);
    if (catFilter) params.set('category', catFilter);
    const res = await apiFetch<any>(`/laws?${params.toString()}`);
    setLaws(res.laws || []);
    setCategories(res.categories || []);
    setActs(res.acts || []);
  };

  useEffect(() => {
    if (mode === 'laws') {
      fetchLaws().catch(() => {});
      apiFetch<any>('/laws/comparisons').then((r) => setComparisons(r.comparisons || [])).catch(() => {});
    } else {
      apiFetch<any>('/constitution/topics').then((r) => setTopics(r.topics || [])).catch(() => {});
    }
  }, [mode, actFilter, catFilter]);

  const bookmark = async (item_type: string, title: string, summary: string, source_url?: string) => {
    await apiFetch('/research/saved', {
      method: 'POST',
      body: JSON.stringify({ item_type, title, summary, source_url }),
    });
    alert('Saved to your Legal Research list.');
  };

  if (mode === 'constitution') {
    return (
      <div className="space-y-5">
        <PageHeader
          title="Constitution, Citizen Rights & Public Order"
          subtitle="Understand fundamental rights, peaceful protest protections, lawful restrictions, arrest safeguards, and complaint remedies."
        />
        <DisclaimerBanner tone="info" title="Peaceful Protest & Lawful Restrictions">
          Peaceful, unarmed protest is a constitutional freedom under Article 19(1)(b) — NOT automatically unlawful. However, reasonable restrictions apply for public order, traffic obstruction, public nuisance, safety, and lawful police directions.
        </DisclaimerBanner>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {topics.map((t) => (
            <div key={t.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <StatusBadge severity="navy"><ShieldHalf className="h-3 w-3" /> {t.article}</StatusBadge>
                  <h3 className="mt-2 text-base font-bold text-slate-900">{t.title}</h3>
                </div>
                <button
                  type="button"
                  onClick={() => bookmark('constitution', `${t.article}: ${t.title}`, t.summary)}
                  className="rounded-lg border border-slate-200 p-1.5 text-slate-500 hover:bg-slate-50 hover:text-navy-800"
                  title="Save to Legal Research"
                >
                  <Bookmark className="h-4 w-4" />
                </button>
              </div>
              <p className="text-sm text-slate-700">{t.summary}</p>
              <div className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600 border-l-2 border-gold-500">
                <strong>Public Order & Remedies:</strong> {t.public_order_note}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Laws, Sections, Rights & Punishments"
        subtitle="Curated, versioned knowledge base covering BNS 2023, BNSS 2023, BSA 2023, Constitution of India, and key Karnataka Acts."
        actions={
          <div className="flex rounded-xl border border-slate-200 bg-white p-1">
            <button type="button" onClick={() => setTab('laws')} className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${tab === 'laws' ? 'bg-navy-800 text-white' : 'text-slate-600'}`}>Searchable Laws ({laws.length})</button>
            <button type="button" onClick={() => setTab('compare')} className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${tab === 'compare' ? 'bg-navy-800 text-white' : 'text-slate-600'}`}>Compare Offences ({comparisons.length})</button>
          </div>
        }
      />

      <DisclaimerBanner tone="amber" title="Statutory Punishment vs Sentencing">
        Listed punishment ranges are statutory ceilings/descriptions — NOT predictions of any person's actual sentence. Always verify current wording & amendments on India Code / Karnataka DPAL.
      </DisclaimerBanner>

      {tab === 'laws' ? (
        <>
          <div className="flex flex-wrap gap-2 rounded-2xl border border-slate-200 bg-white p-3 shadow-sm">
            <form onSubmit={(e) => { e.preventDefault(); fetchLaws(); }} className="relative flex-1 min-w-[200px]">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search section, act, keyword (e.g., theft, 318, rtc, protest)..." className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-xs" />
            </form>
            <select value={actFilter} onChange={(e) => setActFilter(e.target.value)} className="rounded-xl border border-slate-200 px-3 py-2 text-xs">
              <option value="">All Acts</option>
              {acts.map((a) => <option key={a} value={a}>{a}</option>)}
            </select>
            <select value={catFilter} onChange={(e) => setCatFilter(e.target.value)} className="rounded-xl border border-slate-200 px-3 py-2 text-xs">
              <option value="">All Categories</option>
              {categories.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <button type="button" onClick={fetchLaws} className="rounded-xl bg-navy-800 px-4 py-2 text-xs font-semibold text-white">Filter</button>
          </div>

          <div className="space-y-3">
            {laws.map((l) => {
              const simple = lang === 'kn' ? l.simple_kn : lang === 'hi' ? l.simple_hi : l.simple_en;
              return (
                <div key={l.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-2 text-xs">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <StatusBadge severity="navy">{l.act_short_code} · {l.section_number}</StatusBadge>
                        <StatusBadge severity="grey">{l.jurisdiction}</StatusBadge>
                        <StatusBadge severity="green">Checked {l.last_verified_date}</StatusBadge>
                      </div>
                      <h3 className="mt-1.5 text-base font-bold text-slate-900">{l.title}</h3>
                      <div className="text-[11px] text-slate-500">{l.act_name} · {l.amendment_status}</div>
                    </div>
                    <div className="flex gap-2">
                      {l.source_url && (
                        <a href={l.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] text-navy-700 hover:bg-slate-50">
                          Official Source <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                      <button type="button" onClick={() => bookmark('law', `${l.act_short_code} ${l.section_number}: ${l.title}`, l.simple_en, l.source_url)} className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50">
                        <Bookmark className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                  <p className="text-sm text-slate-800">{simple}</p>
                  <div className="rounded-lg bg-slate-50 p-2.5 text-[11px] italic text-slate-600 border-l-2 border-navy-400">
                    <strong>Original Statutory Text / Summary:</strong> {l.statutory_text}
                  </div>
                  <div className="grid grid-cols-1 gap-2 pt-1 sm:grid-cols-3">
                    <div><strong>Cognizable:</strong> {l.cognizable_status || '—'}</div>
                    <div><strong>Bailable:</strong> {l.bailable_status || '—'}</div>
                    <div><strong>Punishment Range:</strong> {l.punishment_range || '—'}</div>
                  </div>
                  {l.ingredients?.length > 0 && (
                    <div className="text-[11px] text-slate-600"><strong>Essential ingredients:</strong> {l.ingredients.join(' · ')}</div>
                  )}
                  {l.procedure_summary && (
                    <div className="text-[11px] text-slate-600"><strong>Procedure:</strong> {l.procedure_summary}</div>
                  )}
                </div>
              );
            })}
          </div>
        </>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {comparisons.map((cmp) => (
            <div key={cmp.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <h3 className="mb-3 text-sm font-bold text-slate-900">{cmp.title}</h3>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-100">
                  <tr><th className="p-2">Aspect</th><th className="p-2">Side A</th><th className="p-2">Side B</th></tr>
                </thead>
                <tbody>
                  {cmp.aspect_rows.map((r: any) => (
                    <tr key={r.aspect} className="border-t border-slate-100">
                      <td className="p-2 font-semibold text-slate-700">{r.aspect}</td>
                      <td className="p-2 text-slate-600">{r.side_a}</td>
                      <td className="p-2 text-slate-600">{r.side_b}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
