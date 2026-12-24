import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Scale, ShieldCheck, UserPlus, LogIn } from 'lucide-react';
import { useAuth } from '../AuthContext';
import { DisclaimerBanner } from '../components/Common';

const DEMO_ACCOUNTS = [
  { email: 'buyer@nyayasaathi.demo', role: 'Land Buyer (has demo plot & duplicate-sale alert)' },
  { email: 'citizen@nyayasaathi.demo', role: 'Citizen / General User' },
  { email: 'student@nyayasaathi.demo', role: 'Student' },
  { email: 'advocate@nyayasaathi.demo', role: 'Registered Advocate (Demo)' },
  { email: 'govt@nyayasaathi.demo', role: 'Govt Legal Cell Officer (Restricted)' },
  { email: 'dept@nyayasaathi.demo', role: 'Govt Dept Officer (Restricted)' },
  { email: 'admin@nyayasaathi.demo', role: 'Platform Admin (Restricted)' },
  { email: 'auditor@nyayasaathi.demo', role: 'System Auditor (Restricted)' },
];

export function LoginPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('buyer@nyayasaathi.demo');
  const [password, setPassword] = useState('DemoUser@2026');
  const [fullName, setFullName] = useState('');
  const [role, setRole] = useState('citizen');
  const [district, setDistrict] = useState('Bengaluru Urban');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register({ email, password, full_name: fullName, role, district });
      }
      navigate('/');
    } catch (err: any) {
      setError(err.message || 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-gradient-to-br from-navy-950 via-navy-900 to-navy-800 p-4 sm:p-8">
      <div className="mx-auto grid w-full max-w-5xl grid-cols-1 overflow-hidden rounded-3xl bg-white shadow-2xl lg:grid-cols-12">
        {/* Left brand panel */}
        <div className="flex flex-col justify-between bg-navy-900 p-8 text-white lg:col-span-5">
          <div>
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gold-500 text-navy-950 shadow">
                <Scale className="h-6 w-6" />
              </div>
              <div>
                <h1 className="text-2xl font-bold tracking-tight">NyayaSaathi</h1>
                <p className="text-xs text-navy-200">न्यायसाथी · ನ್ಯಾಯಸಾಥಿ</p>
              </div>
            </div>
            <h2 className="mt-8 text-xl font-semibold leading-snug text-white">
              Karnataka Legal Assistance, Case Intelligence & Land Verification
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-navy-200">
              AI-assisted legal guidance, document OCR & comparison, 30-year title timelines,
              duplicate-sale risk flags, GPS lookup, student help, and a separate restricted
              government court-order compliance workspace.
            </p>
            <div className="mt-6 space-y-2.5 text-xs text-navy-100">
              {[
                'Role-based access across 10 distinct user roles',
                'Consent-based document sharing & SHA-256 immutable vault',
                'English, Kannada (ಕನ್ನಡ), and Hindi (हिन्दी)',
                'Transparent adapter status for Bhoomi, Dishaank, Kaveri, eCourts & GDA',
              ].map((pt) => (
                <div key={pt} className="flex items-start gap-2">
                  <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-gold-400" />
                  <span>{pt}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-8 rounded-2xl border border-navy-700 bg-navy-800/70 p-3.5 text-[11px] leading-relaxed text-navy-200">
            <strong className="text-gold-400">Transparency Policy:</strong> Official government APIs
            are NOT simulated as live. Demo accounts, sample documents, and placeholder advocate
            profiles are clearly labeled.
          </div>
        </div>

        {/* Right form panel */}
        <div className="flex flex-col justify-center p-6 sm:p-10 lg:col-span-7">
          <div className="mb-5 flex gap-2 rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => setMode('login')}
              className={`flex flex-1 items-center justify-center gap-2 rounded-lg py-2 text-sm font-medium transition ${
                mode === 'login' ? 'bg-white text-navy-900 shadow-sm' : 'text-slate-600'
              }`}
            >
              <LogIn className="h-4 w-4" /> Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('register');
                setEmail('');
                setPassword('');
              }}
              className={`flex flex-1 items-center justify-center gap-2 rounded-lg py-2 text-sm font-medium transition ${
                mode === 'register' ? 'bg-white text-navy-900 shadow-sm' : 'text-slate-600'
              }`}
            >
              <UserPlus className="h-4 w-4" /> Create Account
            </button>
          </div>

          {error && (
            <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3.5">
            {mode === 'register' && (
              <>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Full Name</label>
                  <input
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Enter your full name"
                    className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-navy-600 focus:outline-none"
                  />
                </div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Role</label>
                    <select
                      value={role}
                      onChange={(e) => setRole(e.target.value)}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:border-navy-600 focus:outline-none"
                    >
                      <option value="citizen">Citizen / General User</option>
                      <option value="land_buyer">Land Buyer</option>
                      <option value="land_seller">Land Seller</option>
                      <option value="student">Student</option>
                      <option value="advocate">Registered Advocate</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">Karnataka District</label>
                    <input
                      value={district}
                      onChange={(e) => setDistrict(e.target.value)}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:border-navy-600 focus:outline-none"
                    />
                  </div>
                </div>
              </>
            )}

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Email Address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-navy-600 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Password</label>
              <input
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-navy-600 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-xl bg-navy-800 py-2.5 text-sm font-semibold text-white shadow transition hover:bg-navy-900 disabled:opacity-60"
            >
              {busy ? 'Please wait...' : mode === 'login' ? 'Sign In to NyayaSaathi' : 'Register Account'}
            </button>
          </form>

          {mode === 'login' && (
            <div className="mt-6">
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-700">Quick Demo Role Sign-In</span>
                <span className="text-slate-500">Password: <code>DemoUser@2026</code></span>
              </div>
              <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.email}
                    type="button"
                    onClick={() => {
                      setEmail(acc.email);
                      setPassword('DemoUser@2026');
                    }}
                    className={`rounded-lg border px-2.5 py-1.5 text-left text-[11px] transition ${
                      email === acc.email
                        ? 'border-navy-600 bg-navy-50 text-navy-900'
                        : 'border-slate-200 hover:bg-slate-50 text-slate-700'
                    }`}
                  >
                    <div className="font-semibold truncate">{acc.role}</div>
                    <div className="truncate text-[10px] text-slate-500">{acc.email}</div>
                  </button>
                ))}
              </div>
              <div className="mt-3">
                <DisclaimerBanner tone="info" title="RBAC Notice">
                  Privileged roles (Govt Officers, Admin, Auditor, Researcher) cannot be self-registered.
                </DisclaimerBanner>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
