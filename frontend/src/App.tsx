import React from 'react';
import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './AuthContext';
import { DisclaimerBanner, formatRoleLabel } from './components/Common';
import { Layout } from './components/Layout';
import { AdvocateAIPage } from './pages/AdvocateAIPage';
import { AdvocatesAppointmentsPage } from './pages/AdvocatesAppointmentsPage';
import { CasesEvidencePage } from './pages/CasesEvidencePage';
import { DocumentsPage } from './pages/DocumentsPage';
import { GovtCompliancePage } from './pages/GovtCompliancePage';
import { GPSFinderPage } from './pages/GPSFinderPage';
import { HomePage } from './pages/HomePage';
import { LandVerificationPage } from './pages/LandVerificationPage';
import { LawsConstitutionPage } from './pages/LawsConstitutionPage';
import { LoginPage } from './pages/LoginPage';
import { AdminPage, IntegrationsPage, NotificationsPage, ProfilePage } from './pages/OpsAdminProfilePage';
import { SimulationPage } from './pages/SimulationPage';
import { StudentRightsPage } from './pages/StudentRightsPage';
import { canRoleAccessRoute } from './roleConfig';

function RoleRoute({ path, children }: { path: string; children: React.ReactNode }) {
  const { user } = useAuth();
  if (!canRoleAccessRoute(user?.role, path)) {
    return (
      <div className="mx-auto max-w-xl py-10 space-y-4">
        <DisclaimerBanner tone="danger" title="Module Not Included in Your Role Workspace">
          Your current role (<strong>{formatRoleLabel(user?.role || '')}</strong>) does not include access to <code>{path}</code>. Only relevant tools for your role are shown in your sidebar.
        </DisclaimerBanner>
        <Link to="/" className="inline-block rounded-xl bg-navy-800 px-4 py-2 text-xs font-semibold text-white">
          Return to My Dashboard
        </Link>
      </div>
    );
  }
  return <>{children}</>;
}

function ProtectedRoutes() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm font-medium text-slate-600">
        Loading NyayaSaathi...
      </div>
    );
  }
  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/advocate-ai" element={<RoleRoute path="/advocate-ai"><AdvocateAIPage /></RoleRoute>} />
        <Route path="/documents" element={<RoleRoute path="/documents"><DocumentsPage /></RoleRoute>} />
        <Route path="/cases" element={<RoleRoute path="/cases"><CasesEvidencePage /></RoleRoute>} />
        <Route path="/student" element={<RoleRoute path="/student"><StudentRightsPage /></RoleRoute>} />
        <Route path="/land" element={<RoleRoute path="/land"><LandVerificationPage focusTab="overview" /></RoleRoute>} />
        <Route path="/land/risk-checker" element={<RoleRoute path="/land/risk-checker"><LandVerificationPage focusTab="risk" /></RoleRoute>} />
        <Route path="/land/gda" element={<RoleRoute path="/land/gda"><LandVerificationPage focusTab="gda" /></RoleRoute>} />
        <Route path="/land/gps" element={<RoleRoute path="/land/gps"><GPSFinderPage /></RoleRoute>} />
        <Route path="/laws" element={<RoleRoute path="/laws"><LawsConstitutionPage mode="laws" /></RoleRoute>} />
        <Route path="/constitution" element={<RoleRoute path="/constitution"><LawsConstitutionPage mode="constitution" /></RoleRoute>} />
        <Route path="/simulation" element={<RoleRoute path="/simulation"><SimulationPage /></RoleRoute>} />
        <Route path="/advocates" element={<RoleRoute path="/advocates"><AdvocatesAppointmentsPage mode="directory" /></RoleRoute>} />
        <Route path="/appointments" element={<RoleRoute path="/appointments"><AdvocatesAppointmentsPage mode="appointments" /></RoleRoute>} />
        <Route path="/notifications" element={<RoleRoute path="/notifications"><NotificationsPage /></RoleRoute>} />
        <Route path="/integrations" element={<RoleRoute path="/integrations"><IntegrationsPage /></RoleRoute>} />
        <Route path="/govt-compliance" element={<RoleRoute path="/govt-compliance"><GovtCompliancePage /></RoleRoute>} />
        <Route path="/admin" element={<RoleRoute path="/admin"><AdminPage /></RoleRoute>} />
        <Route path="/profile" element={<RoleRoute path="/profile"><ProfilePage /></RoleRoute>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <ProtectedRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}
