import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Bell,
  LogOut,
  Menu,
  Scale,
  Search,
  UserCircle,
  X,
} from 'lucide-react';
import { apiFetch } from '../api';
import { useAuth } from '../AuthContext';
import { LANG_LABELS, Lang, tr } from '../i18n';
import { ALL_NAV_ITEMS, getRoleConfig } from '../roleConfig';
import { formatRoleLabel } from './Common';

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, lang, setLang, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [searchQ, setSearchQ] = useState('');
  const [searchResults, setSearchResults] = useState<any[] | null>(null);

  const roleCfg = getRoleConfig(user?.role);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQ.trim().length < 2) {
      setSearchResults(null);
      return;
    }
    try {
      const res = await apiFetch<{ results: any[] }>(`/search?q=${encodeURIComponent(searchQ.trim())}`);
      setSearchResults(res.results);
    } catch {
      setSearchResults([]);
    }
  };

  const SidebarContent = (
    <div className="flex h-full flex-col bg-navy-900 text-slate-100">
      <div className="flex items-center justify-between border-b border-navy-800 px-4 py-4">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gold-500 text-navy-950 shadow">
            <Scale className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <div className="text-base font-bold leading-tight tracking-tight text-white">{tr(lang, 'brand')}</div>
            <div className="truncate text-[10px] text-gold-400">{roleCfg.workspaceTitle}</div>
          </div>
        </div>
        <button
          type="button"
          className="rounded-lg p-1 text-navy-200 hover:bg-navy-800 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {roleCfg.groups.map((grp) => (
          <div key={grp.label}>
            <div className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-navy-300">
              {grp.label}
            </div>
            <div className="space-y-0.5">
              {grp.items.map((itemId) => {
                const def = ALL_NAV_ITEMS[itemId];
                if (!def) return null;
                const Icon = def.icon;
                return (
                  <NavLink
                    key={def.to}
                    to={def.to}
                    end={def.to === '/' || def.to === '/land'}
                    onClick={() => setSidebarOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition ${
                        isActive
                          ? 'bg-navy-700 text-white shadow-sm ring-1 ring-gold-500/40'
                          : 'text-slate-300 hover:bg-navy-800 hover:text-white'
                      }`
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span className="truncate">{tr(lang, def.key)}</span>
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-navy-800 p-3">
        <div className="mb-2 rounded-lg bg-navy-800/80 px-2.5 py-2 text-[11px]">
          <div className="truncate font-semibold text-white">{user?.full_name}</div>
          <div className="flex items-center gap-1.5 text-navy-200">
            <span>{formatRoleLabel(user?.role || '')}</span>
            {user?.is_demo && (
              <span className="rounded bg-gold-500/20 px-1.5 py-0.5 text-[9px] font-semibold text-gold-400">
                DEMO
              </span>
            )}
          </div>
        </div>
        <button
          type="button"
          onClick={async () => {
            await logout();
            navigate('/login');
          }}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-navy-700 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-navy-800"
        >
          <LogOut className="h-3.5 w-3.5" />
          {tr(lang, 'signOut')}
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-64 shrink-0 lg:sticky lg:top-0 lg:block lg:h-screen">{SidebarContent}</aside>

      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-900/60" onClick={() => setSidebarOpen(false)} />
          <aside className="relative z-10 w-64 max-w-[80vw]">{SidebarContent}</aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-4 backdrop-blur lg:px-6">
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="relative w-full max-w-md">
              <form onSubmit={handleSearch} className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  value={searchQ}
                  onChange={(e) => {
                    setSearchQ(e.target.value);
                    if (!e.target.value) setSearchResults(null);
                  }}
                  placeholder={tr(lang, 'searchPlaceholder')}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:border-navy-500 focus:bg-white focus:outline-none"
                />
              </form>
              {searchResults && (
                <div className="absolute left-0 right-0 top-11 z-40 rounded-xl border border-slate-200 bg-white p-2 shadow-xl">
                  <div className="mb-1 flex items-center justify-between px-2 text-[11px] font-semibold text-slate-500">
                    <span>Search Results ({searchResults.length})</span>
                    <button type="button" onClick={() => setSearchResults(null)} className="text-slate-400 hover:text-slate-700">
                      Close
                    </button>
                  </div>
                  {searchResults.length === 0 ? (
                    <div className="px-2 py-3 text-xs text-slate-500">No matches found.</div>
                  ) : (
                    searchResults.map((r) => (
                      <button
                        key={`${r.type}-${r.id}`}
                        type="button"
                        onClick={() => {
                          setSearchResults(null);
                          setSearchQ('');
                          navigate(r.route);
                        }}
                        className="flex w-full items-center justify-between rounded-lg px-2 py-2 text-left text-xs hover:bg-slate-50"
                      >
                        <span className="truncate font-medium text-slate-800">{r.title}</span>
                        <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] uppercase text-slate-500">
                          {r.type}
                        </span>
                      </button>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <div className="hidden items-center rounded-xl border border-slate-200 bg-slate-50 p-0.5 sm:flex">
              {(['en', 'kn', 'hi'] as Lang[]).map((l) => (
                <button
                  key={l}
                  type="button"
                  onClick={() => setLang(l)}
                  className={`rounded-lg px-2 py-1 text-[11px] font-medium transition ${
                    lang === l ? 'bg-navy-800 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {LANG_LABELS[l]}
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={() => navigate('/notifications')}
              title="Notifications"
              className="rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-100"
            >
              <Bell className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => navigate('/profile')}
              className="flex items-center gap-2 rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <UserCircle className="h-4 w-4 text-navy-700" />
              <span className="hidden max-w-[120px] truncate md:inline">{user?.full_name}</span>
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 lg:p-6">{children}</main>

        <footer className="border-t border-slate-200 bg-white px-4 py-3 text-center text-[11px] text-slate-500 lg:px-6">
          {tr(lang, 'disclaimer_core')}
        </footer>
      </div>
    </div>
  );
}
