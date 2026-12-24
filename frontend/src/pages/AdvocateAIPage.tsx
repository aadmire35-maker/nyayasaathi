import React, { useEffect, useRef, useState } from 'react';
import {
  Download,
  ExternalLink,
  FileText,
  Mic,
  MicOff,
  Plus,
  Send,
  Trash2,
  Users,
  Volume2,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { apiFetch } from '../api';
import { useAuth } from '../AuthContext';
import { DisclaimerBanner, PageHeader, StatusBadge } from '../components/Common';
import { Lang } from '../i18n';

const SAMPLE_PROMPTS = [
  'Someone has sold the same land to two people.',
  'I want to purchase agricultural or converted land in Karnataka.',
  'My college is not addressing ragging.',
  'I want to file a police complaint (FIR).',
  'I want to know my rights during a peaceful protest.',
  'I have received a court notice.',
];

export function AdvocateAIPage() {
  const { lang } = useAuth();
  const navigate = useNavigate();
  const [conversations, setConversations] = useState<any[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [question, setQuestion] = useState('');
  const [replyLang, setReplyLang] = useState<Lang>(lang);
  const [showStatutory, setShowStatutory] = useState(true);
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);
  const [draftText, setDraftText] = useState<string | null>(null);
  const [chatError, setChatError] = useState('');
  const [llmStatus, setLlmStatus] = useState<any>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const loadConvs = async () => {
    const res = await apiFetch<{ conversations: any[] }>('/advocate-ai/conversations');
    setConversations(res.conversations);
  };

  useEffect(() => {
    loadConvs().catch((e) => setChatError(e.message));
    apiFetch<any>('/system/status').then((s) => setLlmStatus(s.llm)).catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, busy]);

  const openConv = async (id: string) => {
    setActiveId(id);
    setDraftText(null);
    setChatError('');
    const data = await apiFetch<any>(`/advocate-ai/conversations/${id}`);
    setMessages(data.messages);
  };

  const ask = async (textOverride?: string) => {
    const q = (textOverride ?? question).trim();
    if (!q || busy) return;
    setChatError('');
    setBusy(true);
    setQuestion('');
    // Optimistically show user message
    const tempId = `temp-${Date.now()}`;
    setMessages((prev) => [...prev, { id: tempId, role: 'user', content: q, structured_json: {} }]);
    try {
      const res = await apiFetch<any>('/advocate-ai/ask', {
        method: 'POST',
        body: JSON.stringify({ question: q, conversation_id: activeId, language: replyLang }),
      });
      setActiveId(res.conversation_id);
      await openConv(res.conversation_id);
      await loadConvs();
    } catch (e: any) {
      setMessages((prev) => prev.filter((m) => m.id !== tempId));
      setChatError(e.message || 'Failed to get response from Digital Advocate API.');
      setQuestion(q);
    } finally {
      setBusy(false);
    }
  };

  const toggleVoice = () => {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      alert('Voice input is not supported in this browser. Try Chrome/Edge or type your question.');
      return;
    }
    if (listening) {
      setListening(false);
      return;
    }
    const rec = new SR();
    rec.lang = replyLang === 'kn' ? 'kn-IN' : replyLang === 'hi' ? 'hi-IN' : 'en-IN';
    rec.interimResults = false;
    rec.onresult = (ev: any) => {
      const transcript = ev.results?.[0]?.[0]?.transcript || '';
      setQuestion((prev) => (prev ? `${prev} ${transcript}` : transcript));
      setListening(false);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    setListening(true);
    rec.start();
  };

  const speak = (text: string) => {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text.slice(0, 800));
    u.lang = replyLang === 'kn' ? 'kn-IN' : replyLang === 'hi' ? 'hi-IN' : 'en-IN';
    window.speechSynthesis.speak(u);
  };

  const makeDraft = async () => {
    if (!activeId) return;
    const res = await apiFetch<{ draft: string }>(`/advocate-ai/conversations/${activeId}/draft`, { method: 'POST' });
    setDraftText(res.draft);
  };

  const downloadDraft = (text: string, filename = 'nyayasaathi-consultation-summary.txt') => {
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="AI Digital Advocate"
        subtitle="Retrieval-grounded legal guidance in English, Kannada & Hindi — distinguishes allegations from proven facts."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={replyLang}
              onChange={(e) => setReplyLang(e.target.value as Lang)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium"
            >
              <option value="en">Response: English</option>
              <option value="kn">Response: ಕನ್ನಡ (Kannada)</option>
              <option value="hi">Response: हिन्दी (Hindi)</option>
            </select>
            <label className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs">
              <input type="checkbox" checked={showStatutory} onChange={(e) => setShowStatutory(e.target.checked)} />
              Show Original Statutory Text
            </label>
            <button
              type="button"
              onClick={() => navigate('/advocates')}
              className="flex items-center gap-1.5 rounded-xl bg-navy-800 px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy-900"
            >
              <Users className="h-3.5 w-3.5" /> Consult Human Advocate
            </button>
          </div>
        }
      />

      <DisclaimerBanner
        tone={llmStatus?.external_llm_enabled ? 'success' : 'amber'}
        title={llmStatus?.external_llm_enabled ? `Live LLM Active (${llmStatus.provider} · ${llmStatus.model}) + KB RAG` : 'Local Curated KB RAG Mode'}
      >
        {llmStatus?.external_llm_enabled
          ? 'Responses are synthesized by your configured LLM API grounded against NyayaSaathi’s verified local statute database.'
          : 'Working offline against NyayaSaathi’s curated BNS/BNSS/BSA/Constitution/Karnataka Land database. To enable full conversational Gemini/OpenAI/Groq replies, add LLM_PROVIDER and LLM_API_KEY to backend/.env and restart the backend.'}
      </DisclaimerBanner>
      {chatError && <DisclaimerBanner tone="danger" title="API Error">{chatError}</DisclaimerBanner>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm lg:col-span-3">
          <button
            type="button"
            onClick={() => {
              setActiveId(null);
              setMessages([]);
              setDraftText(null);
              setChatError('');
            }}
            className="mb-3 flex w-full items-center justify-center gap-1.5 rounded-xl bg-navy-800 py-2 text-xs font-semibold text-white hover:bg-navy-900"
          >
            <Plus className="h-4 w-4" /> New Consultation
          </button>
          <div className="max-h-[500px] space-y-1 overflow-y-auto">
            {conversations.map((c) => (
              <div
                key={c.id}
                className={`flex items-center justify-between rounded-lg px-2.5 py-2 text-xs ${
                  activeId === c.id ? 'bg-navy-50 font-semibold text-navy-900' : 'text-slate-700 hover:bg-slate-50'
                }`}
              >
                <button type="button" onClick={() => openConv(c.id)} className="min-w-0 flex-1 truncate text-left">
                  {c.title}
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await apiFetch(`/advocate-ai/conversations/${c.id}`, { method: 'DELETE' });
                    if (activeId === c.id) {
                      setActiveId(null);
                      setMessages([]);
                    }
                    loadConvs();
                  }}
                  className="ml-1 text-slate-400 hover:text-rose-600"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
            {conversations.length === 0 && (
              <p className="px-2 py-4 text-center text-xs text-slate-400">No saved consultations yet.</p>
            )}
          </div>
        </div>

        <div className="flex min-h-[560px] flex-col rounded-2xl border border-slate-200 bg-white shadow-sm lg:col-span-9">
          <div className="flex-1 space-y-4 overflow-y-auto p-4">
            {messages.length === 0 && (
              <div className="py-6 text-center">
                <h3 className="text-base font-bold text-slate-800">Describe your legal situation in natural language</h3>
                <p className="mt-1 text-xs text-slate-500">Pick an example below or type/speak your question:</p>
                <div className="mx-auto mt-4 grid max-w-2xl grid-cols-1 gap-2 sm:grid-cols-2">
                  {SAMPLE_PROMPTS.map((sp) => (
                    <button
                      key={sp}
                      type="button"
                      onClick={() => ask(sp)}
                      className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-left text-xs text-slate-700 hover:border-navy-400 hover:bg-navy-50"
                    >
                      {sp}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => (
              <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                {m.role === 'user' ? (
                  <div className="max-w-xl rounded-2xl bg-navy-800 px-4 py-2.5 text-sm text-white">
                    {m.content}
                  </div>
                ) : (
                  <div className="w-full max-w-3xl space-y-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm">
                    <div className="flex items-start justify-between gap-2">
                      <p className="whitespace-pre-line text-slate-800">{m.content}</p>
                      <button
                        type="button"
                        onClick={() => speak(m.content)}
                        title="Read aloud (TTS)"
                        className="shrink-0 rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-100"
                      >
                        <Volume2 className="h-4 w-4" />
                      </button>
                    </div>

                    {m.structured_json?.relevant_laws?.length > 0 && (
                      <div className="space-y-2">
                        <div className="text-xs font-bold uppercase tracking-wider text-navy-800">
                          Potentially Relevant Legal Provisions (With Sources)
                        </div>
                        {m.structured_json.relevant_laws.map((lw: any) => (
                          <div key={lw.id} className="rounded-xl border border-slate-200 bg-white p-3 text-xs">
                            <div className="flex flex-wrap items-center justify-between gap-1">
                              <span className="font-bold text-navy-900">
                                {lw.act_name} — {lw.section_number}: {lw.title}
                              </span>
                              <div className="flex items-center gap-1.5">
                                <StatusBadge severity="navy">Checked {lw.last_verified_date}</StatusBadge>
                                {lw.source_url && (
                                  <a href={lw.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 text-navy-700 hover:underline">
                                    Source <ExternalLink className="h-3 w-3" />
                                  </a>
                                )}
                              </div>
                            </div>
                            <p className="mt-1.5 text-slate-700">{lw.explanation}</p>
                            {showStatutory && (
                              <div className="mt-2 rounded-lg border-l-2 border-navy-400 bg-slate-50 p-2 text-[11px] italic text-slate-600">
                                <strong>Authoritative Summary / Wording:</strong> {lw.statutory_text}
                              </div>
                            )}
                            <div className="mt-1.5 flex flex-wrap gap-2 text-[11px] text-slate-500">
                              {lw.cognizable_status && <span>Cognizable: <strong>{lw.cognizable_status}</strong></span>}
                              {lw.bailable_status && <span>Bailable: <strong>{lw.bailable_status}</strong></span>}
                              {lw.punishment_range && <span>Statutory Range: <strong>{lw.punishment_range}</strong></span>}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    {m.structured_json?.next_steps?.length > 0 && (
                      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                        <div className="rounded-xl border border-slate-200 bg-white p-3 text-xs">
                          <div className="mb-1 font-bold text-slate-800">Lawful Next Steps</div>
                          <ul className="list-disc space-y-1 pl-4 text-slate-600">
                            {m.structured_json.next_steps.map((s: string) => <li key={s}>{s}</li>)}
                          </ul>
                        </div>
                        {(m.structured_json.authorities?.length > 0 || m.structured_json.documents_required?.length > 0) && (
                          <div className="rounded-xl border border-slate-200 bg-white p-3 text-xs">
                            <div className="mb-1 font-bold text-slate-800">Documents &amp; Authorities</div>
                            {m.structured_json.authorities?.length > 0 && (
                              <p className="mb-1 text-slate-600"><strong>Authorities:</strong> {m.structured_json.authorities.join('; ')}</p>
                            )}
                            {m.structured_json.documents_required?.length > 0 && (
                              <p className="text-slate-600"><strong>Documents:</strong> {m.structured_json.documents_required.join('; ')}</p>
                            )}
                          </div>
                        )}
                      </div>
                    )}

                    {m.structured_json?.follow_up_questions?.length > 0 && (
                      <div className="rounded-xl border border-sky-200 bg-sky-50/70 p-3 text-xs">
                        <div className="mb-1 font-semibold text-sky-900">Relevant Follow-up Questions</div>
                        <ul className="list-disc space-y-0.5 pl-4 text-sky-800">
                          {m.structured_json.follow_up_questions.map((fq: string) => <li key={fq}>{fq}</li>)}
                        </ul>
                      </div>
                    )}

                    {m.structured_json?.deadlines_note && (
                      <p className="text-[11px] text-amber-800"><strong>Deadlines:</strong> {m.structured_json.deadlines_note}</p>
                    )}
                  </div>
                )}
              </div>
            ))}
            {busy && (
              <div className="flex justify-start">
                <div className="animate-pulse rounded-2xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-600">
                  Analyzing situation &amp; searching Karnataka/Indian statutes...
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {draftText && (
            <div className="mx-4 mb-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs">
              <div className="mb-2 flex items-center justify-between">
                <span className="font-bold text-emerald-900">Draft Consultation Summary (Review with Advocate)</span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => downloadDraft(draftText)}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-2.5 py-1 text-white"
                  >
                    <Download className="h-3 w-3" /> Download
                  </button>
                  <button type="button" onClick={() => setDraftText(null)} className="text-emerald-800 underline">
                    Hide
                  </button>
                </div>
              </div>
              <pre className="max-h-48 overflow-y-auto whitespace-pre-wrap rounded-lg bg-white p-2.5 font-mono text-[11px] text-slate-800">
                {draftText}
              </pre>
            </div>
          )}

          <div className="border-t border-slate-200 p-3">
            {activeId && (
              <div className="mb-2 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={makeDraft}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <FileText className="h-3.5 w-3.5" /> Prepare Draft Summary
                </button>
                <button
                  type="button"
                  onClick={() => navigate('/cases')}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Organize Evidence in Cases
                </button>
              </div>
            )}
            <div className="flex items-end gap-2">
              <button
                type="button"
                onClick={toggleVoice}
                title="Voice input"
                className={`rounded-xl border p-2.5 ${listening ? 'border-rose-400 bg-rose-50 text-rose-600' : 'border-slate-300 bg-white text-slate-600 hover:bg-slate-50'}`}
              >
                {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>
              <textarea
                rows={2}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    ask();
                  }
                }}
                placeholder="Explain your legal issue (English, Kannada, or Hindi)..."
                className="flex-1 resize-none rounded-xl border border-slate-300 px-3 py-2 text-sm focus:border-navy-600 focus:outline-none"
              />
              <button
                type="button"
                disabled={busy || !question.trim()}
                onClick={() => ask()}
                className="flex items-center gap-1.5 rounded-xl bg-navy-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-navy-900 disabled:opacity-50"
              >
                <Send className="h-4 w-4" /> {busy ? '...' : 'Ask'}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
