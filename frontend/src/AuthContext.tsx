import React, { createContext, useContext, useEffect, useState } from 'react';
import { apiFetch, getToken, setToken } from './api';
import { Lang } from './i18n';

export interface UserInfo {
  id: string;
  email: string;
  full_name: string;
  role: string;
  preferred_lang: Lang;
  phone?: string;
  district?: string;
  mfa_enabled: boolean;
  is_demo: boolean;
}

interface AuthCtx {
  user: UserInfo | null;
  loading: boolean;
  lang: Lang;
  setLang: (l: Lang) => void;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    role: string;
    district?: string;
    preferred_lang?: Lang;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  hasGovtAccess: boolean;
  hasAdminOrAuditorAccess: boolean;
}

const AuthContext = createContext<AuthCtx>(null as any);

const GOVT_ROLES = new Set(['govt_dept_officer', 'govt_legal_officer', 'admin', 'auditor']);
const ADMIN_ROLES = new Set(['admin', 'auditor', 'legal_researcher']);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [lang, setLangState] = useState<Lang>(() => {
    const saved = localStorage.getItem('nyayasaathi_lang') as Lang | null;
    return saved === 'kn' || saved === 'hi' ? saved : 'en';
  });

  const setLang = (l: Lang) => {
    setLangState(l);
    localStorage.setItem('nyayasaathi_lang', l);
    if (user) {
      apiFetch('/auth/me', {
        method: 'PATCH',
        body: JSON.stringify({ preferred_lang: l }),
      }).catch(() => {});
    }
  };

  const refreshUser = async () => {
    const token = getToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const data = await apiFetch<{ user: UserInfo }>('/auth/me');
      setUser(data.user);
      if (data.user.preferred_lang) {
        setLangState(data.user.preferred_lang);
      }
    } catch {
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUser();
    const onUnauth = () => {
      setUser(null);
    };
    window.addEventListener('nyaya:unauthorized', onUnauth);
    return () => window.removeEventListener('nyaya:unauthorized', onUnauth);
  }, []);

  const login = async (email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: UserInfo }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setToken(res.access_token);
    setUser(res.user);
    if (res.user.preferred_lang) setLangState(res.user.preferred_lang);
  };

  const register = async (payload: {
    email: string;
    password: string;
    full_name: string;
    role: string;
    district?: string;
    preferred_lang?: Lang;
  }) => {
    const res = await apiFetch<{ access_token: string; user: UserInfo }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setToken(res.access_token);
    setUser(res.user);
  };

  const logout = async () => {
    try {
      await apiFetch('/auth/logout', { method: 'POST' });
    } catch {}
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        lang,
        setLang,
        login,
        register,
        logout,
        refreshUser,
        hasGovtAccess: !!user && GOVT_ROLES.has(user.role),
        hasAdminOrAuditorAccess: !!user && ADMIN_ROLES.has(user.role),
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
