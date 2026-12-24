import React, { useEffect, useState } from 'react';
import { Calendar, CheckCircle2, MapPin, Users } from 'lucide-react';
import { apiFetch } from '../api';
import { DisclaimerBanner, PageHeader, StatusBadge } from '../components/Common';

export function AdvocatesAppointmentsPage({ mode = 'directory' }: { mode?: 'directory' | 'appointments' }) {
  const [advocates, setAdvocates] = useState<any[]>([]);
  const [appointments, setAppointments] = useState<any[]>([]);
  const [docs, setDocs] = useState<any[]>([]);
  const [bookingAdv, setBookingAdv] = useState<any | null>(null);
  const [scheduledFor, setScheduledFor] = useState('2026-12-28T11:00');
  const [consultMode, setConsultMode] = useState('video');
  const [topic, setTopic] = useState('');
  const [notes, setNotes] = useState('');
  const [consent, setConsent] = useState(false);
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);

  const loadAll = async () => {
    const [aRes, apRes, dRes] = await Promise.all([
      apiFetch<any>('/advocates'),
      apiFetch<any>('/appointments'),
      apiFetch<any>('/documents'),
    ]);
    setAdvocates(aRes.advocates || []);
    setAppointments(apRes.appointments || []);
    setDocs(dRes.documents || []);
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  const book = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bookingAdv) return;
    try {
      await apiFetch('/appointments', {
        method: 'POST',
        body: JSON.stringify({
          advocate_profile_id: bookingAdv.id,
          scheduled_for: scheduledFor,
          mode: consultMode,
          topic,
          notes,
          consent_acknowledged: consent,
          shared_document_ids: selectedDocs,
        }),
      });
      setBookingAdv(null);
      setTopic('');
      setNotes('');
      setConsent(false);
      setSelectedDocs([]);
      await loadAll();
      alert('Appointment recorded in your consultation history.');
    } catch (err: any) {
      alert(err.message);
    }
  };

  if (mode === 'appointments') {
    return (
      <div className="space-y-4">
        <PageHeader title="My Appointments & Consultation History" subtitle="Track bookings, shared documents, reminders, and follow-up responses." />
        <div className="space-y-3">
          {appointments.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-xs text-slate-500">
              No appointments booked yet. Visit "Find an Advocate" to request a consultation.
            </div>
          ) : (
            appointments.map((a) => (
              <div key={a.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm text-xs space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-bold text-slate-900">{a.topic}</span>
                  <StatusBadge severity={a.advocate_is_demo ? 'amber' : 'green'}>{a.status}</StatusBadge>
                </div>
                <div className="text-slate-600">
                  <strong>With:</strong> {a.advocate_name} · <strong>When:</strong> {a.scheduled_for} · <strong>Mode:</strong> {a.mode}
                </div>
                {a.shared_document_ids?.length > 0 && (
                  <div className="text-slate-500">Consented shared documents: {a.shared_document_ids.length}</div>
                )}
                {a.advocate_response && (
                  <div className="rounded-lg bg-slate-50 p-2 text-slate-600">{a.advocate_response}</div>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader title="Human Advocate Directory" subtitle="Book consultations and share documents ONLY with explicit consent." />
      <DisclaimerBanner tone="danger" title="Illustrative Profiles Only">
        All seeded profiles below are <strong>DEMO PLACEHOLDERS — NOT real or bar-verified advocates</strong>. Production onboarding requires Bar Council enrollment verification and manual review.
      </DisclaimerBanner>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
        {advocates.map((adv) => (
          <div key={adv.id} className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm text-xs space-y-3">
            <div className="space-y-2">
              <div className="flex items-start justify-between gap-2">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-navy-50 text-navy-800">
                  <Users className="h-5 w-5" />
                </div>
                <StatusBadge severity="amber">DEMO · NOT BAR-VERIFIED</StatusBadge>
              </div>
              <h3 className="text-sm font-bold text-slate-900">{adv.display_name}</h3>
              <div className="font-mono text-[10px] text-slate-500">Ref: {adv.bar_enrollment_ref}</div>
              <div className="flex items-center gap-1 text-slate-600"><MapPin className="h-3.5 w-3.5" /> {adv.district} — {adv.court_location}</div>
              <div className="flex flex-wrap gap-1">
                {adv.practice_areas.map((pa: string) => <StatusBadge key={pa} severity="navy">{pa}</StatusBadge>)}
              </div>
              <p className="text-slate-600"><strong>Languages:</strong> {adv.languages.join(', ')}</p>
              <p className="text-slate-600"><strong>Modes:</strong> {adv.consultation_modes.join(', ')}</p>
              <p className="text-slate-600"><strong>Availability:</strong> {adv.availability_text}</p>
              <p className="text-slate-600"><strong>Fees:</strong> {adv.fee_range_inr}</p>
            </div>
            <button
              type="button"
              onClick={() => setBookingAdv(adv)}
              className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-navy-800 py-2 font-semibold text-white hover:bg-navy-900"
            >
              <Calendar className="h-3.5 w-3.5" /> Request Consultation (Demo)
            </button>
          </div>
        ))}
      </div>

      {bookingAdv && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form onSubmit={book} className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">Book with {bookingAdv.display_name}</h2>
              <button type="button" onClick={() => setBookingAdv(null)} className="text-slate-500 underline">Cancel</button>
            </div>
            <input required placeholder="Consultation Topic (e.g., Land Title Opinion)" value={topic} onChange={(e) => setTopic(e.target.value)} className="w-full rounded-lg border px-3 py-2" />
            <div className="grid grid-cols-2 gap-2">
              <input type="datetime-local" value={scheduledFor} onChange={(e) => setScheduledFor(e.target.value)} className="rounded-lg border px-3 py-2" />
              <select value={consultMode} onChange={(e) => setConsultMode(e.target.value)} className="rounded-lg border px-3 py-2">
                <option value="video">Video</option>
                <option value="phone">Phone</option>
                <option value="in_person">In-Person</option>
              </select>
            </div>
            <textarea rows={2} placeholder="Brief summary for advocate" value={notes} onChange={(e) => setNotes(e.target.value)} className="w-full rounded-lg border px-3 py-2" />
            {docs.length > 0 && (
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="mb-1.5 font-semibold text-slate-700">Share specific documents (optional):</div>
                <div className="max-h-28 space-y-1 overflow-y-auto">
                  {docs.map((d) => (
                    <label key={d.id} className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={selectedDocs.includes(d.id)}
                        onChange={(e) =>
                          setSelectedDocs((prev) => (e.target.checked ? [...prev, d.id] : prev.filter((x) => x !== d.id)))
                        }
                      />
                      <span className="truncate">{d.original_filename}</span>
                    </label>
                  ))}
                </div>
              </div>
            )}
            <label className="flex items-start gap-2 rounded-lg bg-amber-50 p-2.5 text-amber-900">
              <input required type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5" />
              <span>I explicitly consent to sharing the selected details/documents for this consultation request and understand this demo profile is not bar-verified.</span>
            </label>
            <button type="submit" className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-navy-800 py-2.5 text-sm font-semibold text-white">
              <CheckCircle2 className="h-4 w-4" /> Confirm Booking Request
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
