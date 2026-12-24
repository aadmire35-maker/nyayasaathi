import {
  AlertOctagon,
  Bell,
  BookOpen,
  Briefcase,
  Building2,
  Calendar,
  FileSearch,
  Globe2,
  GraduationCap,
  Home,
  Landmark,
  MapPin,
  MessageSquareText,
  Scale,
  ShieldCheck,
  ShieldHalf,
  UserCircle,
  Users,
} from 'lucide-react';

export interface NavItemDef {
  to: string;
  key: string;
  icon: any;
  desc: string;
  cls: string;
}

export const ALL_NAV_ITEMS: Record<string, NavItemDef> = {
  home: { to: '/', key: 'nav_home', icon: Home, desc: 'Your role dashboard & stats', cls: 'bg-navy-50 text-navy-800' },
  ai: { to: '/advocate-ai', key: 'nav_ai', icon: MessageSquareText, desc: 'Gemini legal chat (EN/KN/HI)', cls: 'bg-navy-50 text-navy-800' },
  docs: { to: '/documents', key: 'nav_docs', icon: FileSearch, desc: 'OCR, identify & compare docs', cls: 'bg-sky-50 text-sky-800' },
  cases: { to: '/cases', key: 'nav_cases', icon: Briefcase, desc: 'SHA-256 vault & checklists', cls: 'bg-indigo-50 text-indigo-800' },
  student: { to: '/student', key: 'nav_student', icon: GraduationCap, desc: 'Confidential campus support', cls: 'bg-purple-50 text-purple-800' },
  land: { to: '/land', key: 'nav_land', icon: Landmark, desc: 'Title chain & due diligence', cls: 'bg-emerald-50 text-emerald-800' },
  gps: { to: '/land/gps', key: 'nav_gps', icon: MapPin, desc: 'Map pin, EXIF & photo clues', cls: 'bg-teal-50 text-teal-800' },
  risk: { to: '/land/risk-checker', key: 'nav_risk', icon: AlertOctagon, desc: 'Duplicate-sale conflict flags', cls: 'bg-rose-50 text-rose-800' },
  gda: { to: '/land/gda', key: 'nav_gda', icon: Building2, desc: 'Gulbarga layout verification', cls: 'bg-violet-50 text-violet-800' },
  laws: { to: '/laws', key: 'nav_laws', icon: BookOpen, desc: 'BNS, BNSS, BSA & KA Acts', cls: 'bg-amber-50 text-amber-800' },
  constitution: { to: '/constitution', key: 'nav_constitution', icon: ShieldHalf, desc: 'Rights & peaceful protest guide', cls: 'bg-orange-50 text-orange-800' },
  simulation: { to: '/simulation', key: 'nav_simulation', icon: Scale, desc: '6-role educational courtroom', cls: 'bg-slate-100 text-slate-800' },
  integrations: { to: '/integrations', key: 'nav_integrations', icon: Globe2, desc: 'Official Karnataka portal links', cls: 'bg-cyan-50 text-cyan-800' },
  advocates: { to: '/advocates', key: 'nav_advocates', icon: Users, desc: 'Directory & consent booking', cls: 'bg-cyan-50 text-cyan-800' },
  appointments: { to: '/appointments', key: 'nav_appointments', icon: Calendar, desc: 'Bookings & consultation log', cls: 'bg-sky-50 text-sky-800' },
  notifications: { to: '/notifications', key: 'nav_notifications', icon: Bell, desc: 'Reminders & saved research', cls: 'bg-amber-50 text-amber-800' },
  govt: { to: '/govt-compliance', key: 'nav_govt', icon: ShieldCheck, desc: 'Court-order compliance tracker', cls: 'bg-gold-500/20 text-navy-900' },
  admin: { to: '/admin', key: 'nav_admin', icon: ShieldCheck, desc: 'Audit logs, roles & legal KB', cls: 'bg-slate-800 text-white' },
  profile: { to: '/profile', key: 'nav_profile', icon: UserCircle, desc: 'Language, privacy & export', cls: 'bg-slate-100 text-slate-700' },
};

export interface RoleWorkspaceConfig {
  workspaceTitle: string;
  heroSubtitle: string;
  heroGradient: string;
  primaryCTA: { label: string; to: string };
  secondaryCTA: { label: string; to: string };
  groups: { label: string; items: string[] }[];
  quickActions: string[];
  allowedRoutes: string[]; // path prefixes (exact for '/')
}

export const ROLE_CONFIGS: Record<string, RoleWorkspaceConfig> = {
  citizen: {
    workspaceTitle: 'Citizen Legal Workspace',
    heroSubtitle: 'Understand your rights, ask the AI Digital Advocate, organize evidence, and consult human advocates.',
    heroGradient: 'from-navy-900 via-navy-800 to-navy-700',
    primaryCTA: { label: 'Ask Digital Advocate', to: '/advocate-ai' },
    secondaryCTA: { label: 'Start a Case / Evidence', to: '/cases' },
    groups: [
      { label: 'Citizen Assistance', items: ['home', 'ai', 'docs', 'cases'] },
      { label: 'Laws & Rights', items: ['laws', 'constitution', 'simulation'] },
      { label: 'Advocates & Account', items: ['advocates', 'appointments', 'notifications', 'profile'] },
    ],
    quickActions: ['ai', 'docs', 'cases', 'laws', 'constitution', 'advocates', 'simulation'],
    allowedRoutes: ['/', '/advocate-ai', '/documents', '/cases', '/laws', '/constitution', '/simulation', '/advocates', '/appointments', '/notifications', '/profile'],
  },
  land_buyer: {
    workspaceTitle: 'Land Buyer Due-Diligence Workspace',
    heroSubtitle: 'Verify title chains, scan RTC/EC/Sale Deeds, check duplicate-sale conflicts, locate parcels via GPS & photos, and review GDA layouts.',
    heroGradient: 'from-emerald-900 via-teal-800 to-navy-900',
    primaryCTA: { label: 'Verify Land Property', to: '/land' },
    secondaryCTA: { label: 'GPS / Photo Land Finder', to: '/land/gps' },
    groups: [
      { label: 'Property Verification', items: ['home', 'land', 'gps', 'risk', 'gda'] },
      { label: 'Documents & Guidance', items: ['docs', 'ai', 'integrations', 'laws'] },
      { label: 'Advocates & Account', items: ['advocates', 'appointments', 'notifications', 'profile'] },
    ],
    quickActions: ['land', 'gps', 'risk', 'gda', 'docs', 'ai', 'integrations', 'advocates'],
    allowedRoutes: ['/', '/land', '/land/gps', '/land/risk-checker', '/land/gda', '/documents', '/advocate-ai', '/integrations', '/laws', '/advocates', '/appointments', '/notifications', '/profile'],
  },
  land_seller: {
    workspaceTitle: 'Land Seller Document-Sharing Workspace',
    heroSubtitle: 'Prepare, verify, and consent-share your property documents and survey details transparently with buyers or advocates.',
    heroGradient: 'from-teal-900 via-navy-800 to-slate-900',
    primaryCTA: { label: 'Upload Seller Documents', to: '/documents' },
    secondaryCTA: { label: 'GPS Land Pin', to: '/land/gps' },
    groups: [
      { label: 'Seller Tools', items: ['home', 'docs', 'land', 'gps'] },
      { label: 'Reference & Sharing', items: ['ai', 'integrations', 'advocates', 'appointments'] },
      { label: 'Account', items: ['notifications', 'profile'] },
    ],
    quickActions: ['docs', 'land', 'gps', 'ai', 'integrations', 'advocates'],
    allowedRoutes: ['/', '/documents', '/land', '/land/gps', '/advocate-ai', '/integrations', '/advocates', '/appointments', '/notifications', '/profile'],
  },
  student: {
    workspaceTitle: 'Student Rights & Safety Portal',
    heroSubtitle: 'Confidential, trauma-informed support for ragging, bullying, cyberbullying, hostel grievances, and campus rights.',
    heroGradient: 'from-purple-950 via-indigo-900 to-navy-900',
    primaryCTA: { label: 'Open Student Help', to: '/student' },
    secondaryCTA: { label: 'Ask Digital Advocate', to: '/advocate-ai' },
    groups: [
      { label: 'Student Support', items: ['home', 'student', 'ai', 'cases', 'docs'] },
      { label: 'Rights & Learning', items: ['constitution', 'laws', 'simulation'] },
      { label: 'Advocates & Privacy', items: ['advocates', 'appointments', 'notifications', 'profile'] },
    ],
    quickActions: ['student', 'ai', 'cases', 'docs', 'constitution', 'laws', 'simulation', 'advocates'],
    allowedRoutes: ['/', '/student', '/advocate-ai', '/cases', '/documents', '/constitution', '/laws', '/simulation', '/advocates', '/appointments', '/notifications', '/profile'],
  },
  advocate: {
    workspaceTitle: 'Advocate Practice & Review Workspace',
    heroSubtitle: 'Review client-consented documents, shared cases, property conflict reports, appointments, and Karnataka/Indian statutes.',
    heroGradient: 'from-slate-900 via-navy-900 to-indigo-950',
    primaryCTA: { label: 'View Consented Documents', to: '/documents' },
    secondaryCTA: { label: 'My Appointments', to: '/appointments' },
    groups: [
      { label: 'Client Matters (Consented)', items: ['home', 'docs', 'cases', 'appointments'] },
      { label: 'Land & Legal Research', items: ['land', 'risk', 'laws', 'constitution', 'simulation', 'integrations'] },
      { label: 'Assistant & Account', items: ['ai', 'notifications', 'profile'] },
    ],
    quickActions: ['docs', 'cases', 'appointments', 'laws', 'land', 'risk', 'simulation', 'ai'],
    allowedRoutes: ['/', '/documents', '/cases', '/appointments', '/land', '/land/risk-checker', '/land/gps', '/land/gda', '/laws', '/constitution', '/simulation', '/integrations', '/advocate-ai', '/notifications', '/profile'],
  },
  legal_researcher: {
    workspaceTitle: 'Legal Research & Knowledge Base Workspace',
    heroSubtitle: 'Maintain curated Indian & Karnataka statutes, track amendment updates, run simulations, and verify authoritative links.',
    heroGradient: 'from-amber-950 via-slate-900 to-navy-950',
    primaryCTA: { label: 'Manage Legal Updates', to: '/admin' },
    secondaryCTA: { label: 'Browse Laws DB', to: '/laws' },
    groups: [
      { label: 'Legal Knowledge Base', items: ['home', 'admin', 'laws', 'constitution'] },
      { label: 'Analysis & Sources', items: ['simulation', 'integrations', 'ai'] },
      { label: 'Account', items: ['notifications', 'profile'] },
    ],
    quickActions: ['admin', 'laws', 'constitution', 'simulation', 'integrations', 'ai'],
    allowedRoutes: ['/', '/admin', '/laws', '/constitution', '/simulation', '/integrations', '/advocate-ai', '/notifications', '/profile'],
  },
  govt_legal_officer: {
    workspaceTitle: 'Govt Legal Cell Compliance Workspace',
    heroSubtitle: 'RESTRICTED: Ingest court orders, verify Gemini-extracted operative directions, allocate departments, and finalize compliance.',
    heroGradient: 'from-navy-950 via-slate-900 to-emerald-950',
    primaryCTA: { label: 'Open Court-Order Compliance', to: '/govt-compliance' },
    secondaryCTA: { label: 'Official Data Hub', to: '/integrations' },
    groups: [
      { label: 'Authorized Govt Compliance', items: ['home', 'govt', 'docs', 'integrations'] },
      { label: 'Legal Reference', items: ['laws', 'constitution'] },
      { label: 'Account', items: ['notifications', 'profile'] },
    ],
    quickActions: ['govt', 'docs', 'integrations', 'laws', 'notifications'],
    allowedRoutes: ['/', '/govt-compliance', '/documents', '/integrations', '/laws', '/constitution', '/notifications', '/profile'],
  },
  govt_dept_officer: {
    workspaceTitle: 'Govt Department Action Workspace',
    heroSubtitle: 'RESTRICTED: Track assigned court-order obligations and log department compliance evidence securely.',
    heroGradient: 'from-slate-900 via-navy-950 to-slate-800',
    primaryCTA: { label: 'My Assigned Obligations', to: '/govt-compliance' },
    secondaryCTA: { label: 'Upload Evidence Doc', to: '/documents' },
    groups: [
      { label: 'Department Compliance', items: ['home', 'govt', 'docs'] },
      { label: 'Account', items: ['notifications', 'profile'] },
    ],
    quickActions: ['govt', 'docs', 'notifications'],
    allowedRoutes: ['/', '/govt-compliance', '/documents', '/notifications', '/profile'],
  },
  auditor: {
    workspaceTitle: 'System Auditor & Oversight Workspace',
    heroSubtitle: 'RESTRICTED (Read-Only): Review immutable RBAC audit logs, user role assignments, and government compliance status.',
    heroGradient: 'from-slate-950 via-zinc-900 to-navy-950',
    primaryCTA: { label: 'Inspect Audit Logs', to: '/admin' },
    secondaryCTA: { label: 'View Govt Compliance', to: '/govt-compliance' },
    groups: [
      { label: 'Oversight & Audit', items: ['home', 'admin', 'govt', 'integrations'] },
      { label: 'Account', items: ['notifications', 'profile'] },
    ],
    quickActions: ['admin', 'govt', 'integrations', 'notifications'],
    allowedRoutes: ['/', '/admin', '/govt-compliance', '/integrations', '/notifications', '/profile'],
  },
  admin: {
    workspaceTitle: 'Platform Administrator Console',
    heroSubtitle: 'Manage user roles, audit logs, versioned legal knowledge base, official integration adapters, and restricted compliance oversight.',
    heroGradient: 'from-zinc-950 via-navy-950 to-slate-900',
    primaryCTA: { label: 'Admin & Audit Console', to: '/admin' },
    secondaryCTA: { label: 'Govt Compliance', to: '/govt-compliance' },
    groups: [
      { label: 'Administration', items: ['home', 'admin', 'govt', 'integrations'] },
      { label: 'Knowledge & Tools', items: ['laws', 'constitution', 'docs', 'ai'] },
      { label: 'Account', items: ['notifications', 'profile'] },
    ],
    quickActions: ['admin', 'govt', 'integrations', 'laws', 'docs', 'ai'],
    allowedRoutes: ['/', '/admin', '/govt-compliance', '/integrations', '/laws', '/constitution', '/documents', '/advocate-ai', '/notifications', '/profile'],
  },
};

export function getRoleConfig(role?: string): RoleWorkspaceConfig {
  return ROLE_CONFIGS[role || 'citizen'] || ROLE_CONFIGS.citizen;
}

export function canRoleAccessRoute(role: string | undefined, path: string): boolean {
  const cfg = getRoleConfig(role);
  return cfg.allowedRoutes.includes(path);
}
