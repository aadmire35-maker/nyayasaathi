import React, { useEffect, useState } from 'react';
import {
  BookMarked,
  Camera,
  Download,
  FileCheck2,
  GitCompare,
  Save,
  Share2,
  Trash2,
  Upload,
} from 'lucide-react';
import { apiFetch, downloadProtectedFile } from '../api';
import { DisclaimerBanner, EmptyState, PageHeader, StatusBadge } from '../components/Common';

export function DocumentsPage() {
  const [tab, setTab] = useState<'my' | 'compare' | 'library'>('my');
  const [docs, setDocs] = useState<any[]>([]);
  const [sharedDocs, setSharedDocs] = useState<any[]>([]);
  const [samples, setSamples] = useState<any[]>([]);
  const [tesseractOk, setTesseractOk] = useState(false);
  const [ocrCaps, setOcrCaps] = useState<any>(null);
  const [uploadErr, setUploadErr] = useState('');
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [landProjects, setLandProjects] = useState<any[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<any | null>(null);

  // Upload state
  const [file, setFile] = useState<File | null>(null);
  const [manualText, setManualText] = useState('');
  const [declaredType, setDeclaredType] = useState('');
  const [targetProjectId, setTargetProjectId] = useState('');
  const [uploading, setUploading] = useState(false);

  // Edit correction state
  const [editType, setEditType] = useState('');
  const [editFields, setEditFields] = useState('');

  // Compare state
  const [cmpA, setCmpA] = useState('');
  const [cmpB, setCmpB] = useState('');
  const [cmpResult, setCmpResult] = useState<any>(null);

  // Library filter
  const [libCat, setLibCat] = useState('All');
  const [activeSample, setActiveSample] = useState<any | null>(null);

  // Share consent
  const [shareEmail, setShareEmail] = useState('');

  const loadAll = async () => {
    const [dRes, sRes, lRes] = await Promise.all([
      apiFetch<any>('/documents'),
      apiFetch<any>('/documents/library/samples'),
      apiFetch<any>('/land/projects'),
    ]);
    setDocs(dRes.documents || []);
    setSharedDocs(dRes.shared_with_me || []);
    setTesseractOk(!!dRes.tesseract_available);
    setOcrCaps(dRes.ocr_capabilities || null);
    setSamples(sRes.samples || []);
    setLandProjects(lRes.projects || []);
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    let objUrl: string | null = null;
    if (selectedDoc?.id) {
      const token = localStorage.getItem('nyayasaathi_token');
      fetch(`/api/v1/documents/${selectedDoc.id}/file`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
        .then((r) => (r.ok ? r.blob() : null))
        .then((blob) => {
          if (active && blob) {
            objUrl = URL.createObjectURL(blob);
            setPreviewUrl(objUrl);
          }
        })
        .catch(() => setPreviewUrl(null));
    } else {
      setPreviewUrl(null);
    }
    return () => {
      active = false;
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [selectedDoc?.id]);

  const selectDoc = (d: any) => {
    setSelectedDoc(d);
    setEditType(d.effective_doc_type || 'unknown');
    setEditFields(JSON.stringify(d.extracted_fields || {}, null, 2));
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setUploadErr('');
    try {
      const fd = new FormData();
      fd.append('file', file);
      if (manualText.trim()) fd.append('manual_text', manualText);
      if (declaredType) fd.append('declared_doc_type', declaredType);
      if (targetProjectId) fd.append('land_project_id', targetProjectId);
      const created = await apiFetch<any>('/documents/upload', { method: 'POST', body: fd });
      setFile(null);
      setManualText('');
      setDeclaredType('');
      await loadAll();
      selectDoc(created);
    } catch (err: any) {
      setUploadErr(err.message || 'Upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const saveCorrections = async () => {
    if (!selectedDoc) return;
    try {
      const parsed = JSON.parse(editFields || '{}');
      const updated = await apiFetch<any>(`/documents/${selectedDoc.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ user_doc_type: editType, extracted_fields: parsed }),
      });
      await loadAll();
      selectDoc(updated);
      alert('Corrections saved. Original immutable file hash preserved.');
    } catch (err: any) {
      alert(`Could not save: ${err.message}`);
    }
  };

  const runCompare = async () => {
    if (!cmpA || !cmpB) return;
    const res = await apiFetch<any>('/documents/compare', {
      method: 'POST',
      body: JSON.stringify({ doc_a_id: cmpA, doc_b_id: cmpB }),
    });
    setCmpResult(res);
  };

  const shareDoc = async () => {
    if (!selectedDoc || !shareEmail.trim()) return;
    try {
      await apiFetch(`/documents/${selectedDoc.id}/share`, {
        method: 'POST',
        body: JSON.stringify({ recipient_email: shareEmail.trim(), purpose: 'Legal consultation review' }),
      });
      setShareEmail('');
      alert('Document shared with explicit consent logged.');
    } catch (err: any) {
      alert(err.message);
    }
  };

  const categories = ['All', ...Array.from(new Set(samples.map((s) => s.category)))];
  const filteredSamples = libCat === 'All' ? samples : samples.filter((s) => s.category === libCat);

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI Legal Document Recognition & Library"
        subtitle="Upload PDFs, images, or camera captures for quality inspection, OCR/text extraction, classification, EN/KN/HI explanation, and side-by-side comparison."
        actions={
          <div className="flex rounded-xl border border-slate-200 bg-white p-1">
            {[
              { id: 'my', label: 'Upload & My Docs', icon: FileCheck2 },
              { id: 'compare', label: 'Side-by-Side Compare', icon: GitCompare },
              { id: 'library', label: `Sample Gallery (${samples.length})`, icon: BookMarked },
            ].map((t) => {
              const Icon = t.icon;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTab(t.id as any)}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    tab === t.id ? 'bg-navy-800 text-white' : 'text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" /> {t.label}
                </button>
              );
            })}
          </div>
        }
      />

      <DisclaimerBanner tone={ocrCaps?.active_image_ocr && ocrCaps.active_image_ocr !== 'none' ? 'success' : 'amber'} title="OCR & Authenticity Status">
        Active Image OCR Engine: <strong>{ocrCaps?.active_image_ocr || (tesseractOk ? 'tesseract_local' : 'checking...')}</strong> · PDF text extraction &amp; image blur/EXIF checks enabled. Readability or OCR confidence NEVER proves a document is genuine.
      </DisclaimerBanner>
      {uploadErr && <DisclaimerBanner tone="danger" title="Upload Error">{uploadErr}</DisclaimerBanner>}

      {tab === 'my' && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* Upload panel */}
          <div className="space-y-4 lg:col-span-4">
            <form onSubmit={handleUpload} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
              <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <Upload className="h-4 w-4 text-navy-700" /> Upload Document
              </h2>
              <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-4 text-center hover:border-navy-400">
                <Camera className="mb-1 h-6 w-6 text-slate-400" />
                <span className="text-xs font-medium text-slate-700">
                  {file ? file.name : 'Click to select PDF, JPG, PNG, TIFF, or TXT'}
                </span>
                <span className="text-[10px] text-slate-500">Original file stored immutable with SHA-256 hash</span>
                <input
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg,.webp,.tif,.tiff,.txt,.bmp"
                  capture="environment"
                  className="hidden"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
              </label>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Link to Land Project (optional)</label>
                <select
                  value={targetProjectId}
                  onChange={(e) => setTargetProjectId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
                >
                  <option value="">— General Document —</option>
                  {landProjects.map((p) => (
                    <option key={p.id} value={p.id}>{p.title}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Override Document Type (optional)</label>
                <select
                  value={declaredType}
                  onChange={(e) => setDeclaredType(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
                >
                  <option value="">Auto-detect by AI classifier</option>
                  {samples.map((s) => (
                    <option key={s.code} value={s.code}>{s.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Paste Visible Text (helpful for scanned photos)</label>
                <textarea
                  rows={3}
                  value={manualText}
                  onChange={(e) => setManualText(e.target.value)}
                  placeholder="Optional: paste text from document (e.g., Sale Deed, Survey No: 42/2, Extent: 2400 sq.ft...)"
                  className="w-full rounded-lg border border-slate-300 p-2 text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={!file || uploading}
                className="w-full rounded-xl bg-navy-800 py-2 text-xs font-semibold text-white hover:bg-navy-900 disabled:opacity-50"
              >
                {uploading ? 'Analyzing & Hashing...' : 'Analyze & Save Document'}
              </button>
            </form>

            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">My Uploaded Documents ({docs.length})</h3>
              <div className="max-h-72 space-y-1.5 overflow-y-auto">
                {docs.map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => selectDoc(d)}
                    className={`w-full rounded-xl border px-3 py-2 text-left text-xs transition ${
                      selectedDoc?.id === d.id ? 'border-navy-600 bg-navy-50' : 'border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    <div className="truncate font-semibold text-slate-800">{d.original_filename}</div>
                    <div className="mt-0.5 flex items-center justify-between text-[10px] text-slate-500">
                      <span className="truncate">{d.doc_type_label}</span>
                      <span>{Math.round((d.confidence_score || 0) * 100)}%</span>
                    </div>
                  </button>
                ))}
                {docs.length === 0 && <p className="py-4 text-center text-xs text-slate-400">No documents yet.</p>}
              </div>
              {sharedDocs.length > 0 && (
                <div className="mt-4 border-t border-slate-100 pt-3">
                  <h4 className="mb-1.5 text-[11px] font-bold uppercase text-emerald-700">Shared With Me (Consent)</h4>
                  {sharedDocs.map((d) => (
                    <button key={d.id} type="button" onClick={() => selectDoc(d)} className="w-full truncate rounded-lg bg-emerald-50 px-2.5 py-1.5 text-left text-xs text-emerald-900">
                      {d.original_filename}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Detail panel */}
          <div className="lg:col-span-8">
            {!selectedDoc ? (
              <EmptyState
                icon={FileCheck2}
                title="Select or upload a document to inspect"
                description="View detected document type, confidence level, quality/blur warnings, extracted fields, EN/KN/HI explanations, SHA-256 hash, and warning flags."
              />
            ) : (
              <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-3">
                  <div>
                    <h2 className="text-lg font-bold text-slate-900">{selectedDoc.original_filename}</h2>
                    <div className="mt-1 flex flex-wrap items-center gap-2">
                      <StatusBadge severity="navy">{selectedDoc.doc_type_label}</StatusBadge>
                      <StatusBadge severity={selectedDoc.confidence_score >= 0.7 ? 'green' : 'amber'}>
                        Confidence: {Math.round((selectedDoc.confidence_score || 0) * 100)}%
                      </StatusBadge>
                      <StatusBadge severity="grey">{selectedDoc.page_count} page(s)</StatusBadge>
                      <StatusBadge severity="grey">{selectedDoc.ocr_engine}</StatusBadge>
                      {selectedDoc.user_corrected && <StatusBadge severity="green">User Corrected</StatusBadge>}
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => downloadProtectedFile(`/documents/${selectedDoc.id}/file`, selectedDoc.original_filename)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-50"
                    >
                      <Download className="h-3.5 w-3.5" /> Original File
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await apiFetch(`/documents/${selectedDoc.id}`, { method: 'DELETE' });
                        setSelectedDoc(null);
                        loadAll();
                      }}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-medium text-rose-700"
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Delete
                    </button>
                  </div>
                </div>

                <div className="rounded-xl bg-slate-50 px-3 py-2 font-mono text-[10px] text-slate-600 break-all">
                  <strong>SHA-256 Integrity Hash:</strong> {selectedDoc.sha256_hash}
                </div>

                {previewUrl && (selectedDoc.mime_type?.startsWith('image/') || /\.(png|jpe?g|webp|bmp|gif)$/i.test(selectedDoc.original_filename)) && (
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-2 text-center">
                    <img src={previewUrl} alt={selectedDoc.original_filename} className="mx-auto max-h-72 rounded-lg object-contain" />
                  </div>
                )}
                {previewUrl && (selectedDoc.mime_type === 'application/pdf' || /\.pdf$/i.test(selectedDoc.original_filename)) && (
                  <div className="rounded-xl border border-slate-200 overflow-hidden bg-slate-100">
                    <iframe src={previewUrl} title={selectedDoc.original_filename} className="h-72 w-full" />
                  </div>
                )}

                {/* Multilingual explanation */}
                <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                  <div className="rounded-xl border border-slate-200 p-3 text-xs">
                    <div className="mb-1 font-bold text-navy-800">English Explanation</div>
                    <p className="text-slate-700">{selectedDoc.explanation_en}</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-3 text-xs">
                    <div className="mb-1 font-bold text-navy-800">ಕನ್ನಡ ವಿವರಣೆ</div>
                    <p className="text-slate-700">{selectedDoc.explanation_kn}</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-3 text-xs">
                    <div className="mb-1 font-bold text-navy-800">हिन्दी व्याख्या</div>
                    <p className="text-slate-700">{selectedDoc.explanation_hi}</p>
                  </div>
                </div>

                {/* Quality & Warnings */}
                {(selectedDoc.warning_flags_json || []).length > 0 && (
                  <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs">
                    <div className="mb-1 font-bold text-amber-900">Review Flags & Quality Checks</div>
                    <ul className="list-disc space-y-1 pl-4 text-amber-800">
                      {selectedDoc.warning_flags_json.map((w: string, idx: number) => <li key={idx}>{w}</li>)}
                    </ul>
                  </div>
                )}

                {/* User Correction Editor */}
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-bold text-slate-700">Correct Document Type</label>
                    <select value={editType} onChange={(e) => setEditType(e.target.value)} className="mb-3 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs">
                      <option value="unknown">Unknown / Unclassified</option>
                      {samples.map((s) => (
                        <option key={s.code} value={s.code}>{s.name}</option>
                      ))}
                    </select>
                    <label className="mb-1 block text-xs font-bold text-slate-700">Extracted Fields (Editable JSON)</label>
                    <textarea
                      rows={7}
                      value={editFields}
                      onChange={(e) => setEditFields(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 p-2 font-mono text-[11px]"
                    />
                    <button
                      type="button"
                      onClick={saveCorrections}
                      className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-navy-800 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      <Save className="h-3.5 w-3.5" /> Save Corrections
                    </button>
                  </div>
                  <div>
                    <div className="mb-1 text-xs font-bold text-slate-700">Extracted Text Preview</div>
                    <pre className="max-h-56 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-2.5 font-mono text-[11px] text-slate-700">
                      {selectedDoc.extracted_text || '(No embedded text extracted — paste text on upload or review visual scan.)'}
                    </pre>
                    <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
                      <div className="mb-1.5 flex items-center gap-1.5 text-xs font-bold text-slate-700">
                        <Share2 className="h-3.5 w-3.5" /> Consent-Based Document Share
                      </div>
                      <div className="flex gap-2">
                        <input
                          value={shareEmail}
                          onChange={(e) => setShareEmail(e.target.value)}
                          placeholder="advocate@nyayasaathi.demo"
                          className="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                        />
                        <button type="button" onClick={shareDoc} className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white">
                          Share
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'compare' && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <h2 className="text-base font-bold text-slate-900">Side-by-Side Document Field Comparison</h2>
          <p className="text-xs text-slate-500">Compare names, dates, survey numbers, property extent, and boundaries across two uploaded documents.</p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <select value={cmpA} onChange={(e) => setCmpA(e.target.value)} className="rounded-xl border border-slate-300 px-3 py-2 text-xs">
              <option value="">Select Document A...</option>
              {docs.map((d) => <option key={d.id} value={d.id}>{d.original_filename}</option>)}
            </select>
            <select value={cmpB} onChange={(e) => setCmpB(e.target.value)} className="rounded-xl border border-slate-300 px-3 py-2 text-xs">
              <option value="">Select Document B...</option>
              {docs.map((d) => <option key={d.id} value={d.id}>{d.original_filename}</option>)}
            </select>
            <button
              type="button"
              onClick={runCompare}
              disabled={!cmpA || !cmpB}
              className="rounded-xl bg-navy-800 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
            >
              Compare Fields
            </button>
          </div>
          {cmpResult && (
            <div className="space-y-3">
              <DisclaimerBanner tone={cmpResult.differences.some((d: any) => d.status === 'mismatch') ? 'danger' : 'info'}>
                {cmpResult.summary}
              </DisclaimerBanner>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-100 text-slate-700">
                    <tr>
                      <th className="p-2.5">Field</th>
                      <th className="p-2.5">{cmpResult.doc_a.filename}</th>
                      <th className="p-2.5">{cmpResult.doc_b.filename}</th>
                      <th className="p-2.5">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {cmpResult.differences.map((row: any) => (
                      <tr key={row.field} className="border-t border-slate-100">
                        <td className="p-2.5 font-semibold">{row.label}</td>
                        <td className="p-2.5">{row.doc_a_value}</td>
                        <td className="p-2.5">{row.doc_b_value}</td>
                        <td className="p-2.5">
                          <StatusBadge severity={row.status === 'match' ? 'green' : row.status === 'mismatch' ? 'red' : 'amber'}>
                            {row.status}
                          </StatusBadge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === 'library' && (
        <div className="space-y-4">
          <DisclaimerBanner tone="danger" title="Illustrative Sample Gallery Only">
            None of the cards below are genuine government certificates. They are educational visual guides showing what each Karnataka document means and what it does NOT prove.
          </DisclaimerBanner>
          <div className="flex flex-wrap gap-1.5">
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setLibCat(cat)}
                className={`rounded-full border px-3 py-1 text-xs font-medium ${
                  libCat === cat ? 'border-navy-800 bg-navy-800 text-white' : 'border-slate-300 bg-white text-slate-700'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {filteredSamples.map((s) => (
              <button
                key={s.code}
                type="button"
                onClick={() => setActiveSample(s)}
                className="overflow-hidden rounded-2xl border border-slate-200 bg-white text-left shadow-sm transition hover:border-navy-400 hover:shadow"
              >
                {/* Illustrative SVG mock certificate clearly watermarked */}
                <div className="relative h-32 p-3 text-white" style={{ background: s.sample_accent }}>
                  <div className="absolute right-2 top-2 rounded bg-white/20 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider">
                    Illustrative Sample
                  </div>
                  <div className="mt-2 text-[10px] uppercase tracking-wider opacity-80">{s.category}</div>
                  <div className="mt-1 text-sm font-bold leading-tight">{s.name}</div>
                  <div className="mt-3 space-y-0.5 font-mono text-[9px] opacity-85">
                    {(s.sample_fields || []).map((f: string) => <div key={f}>{f}</div>)}
                  </div>
                </div>
                <div className="p-3.5 text-xs">
                  <p className="line-clamp-2 text-slate-600">{s.meaning}</p>
                  <div className="mt-2 font-semibold text-navy-700">View checks, warning signs & source →</div>
                </div>
              </button>
            ))}
          </div>

          {activeSample && (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
              <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
                <div className="mb-3 flex items-start justify-between gap-2">
                  <div>
                    <StatusBadge severity="red">ILLUSTRATIVE SAMPLE — NOT A GOVT CERTIFICATE</StatusBadge>
                    <h2 className="mt-2 text-lg font-bold text-slate-900">{activeSample.name}</h2>
                  </div>
                  <button type="button" onClick={() => setActiveSample(null)} className="rounded-lg border px-2.5 py-1 text-xs">
                    Close
                  </button>
                </div>
                <div className="space-y-3 text-xs text-slate-700">
                  <p><strong>What it means:</strong> {activeSample.meaning}</p>
                  <p><strong>Who issues it:</strong> {activeSample.issuing_authority}</p>
                  <p><strong>Why needed:</strong> {activeSample.why_needed}</p>
                  <div className="rounded-xl bg-rose-50 p-3 text-rose-900">
                    <strong>What it does NOT prove:</strong> {activeSample.does_not_prove}
                  </div>
                  <div>
                    <strong>Details to check:</strong>
                    <ul className="mt-1 list-disc pl-5">{activeSample.details_to_check.map((x: string) => <li key={x}>{x}</li>)}</ul>
                  </div>
                  <div>
                    <strong>Warning signs:</strong>
                    <ul className="mt-1 list-disc pl-5 text-amber-800">{activeSample.warning_signs.map((x: string) => <li key={x}>{x}</li>)}</ul>
                  </div>
                  <p><strong>Compare with:</strong> {activeSample.compare_with.join(', ')}</p>
                  <p><strong>Where to obtain / verify:</strong> {activeSample.where_to_obtain}</p>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
