import { BrowserRouter, Route, Routes } from "react-router-dom";

import { AuthProvider, LanguageProvider, ToastProvider, VocabProvider } from "@/app/providers";
import { AdminShell, CitizenShell, GuestOnly, RequireAuth } from "@/components/layout";
import { DocumentsPage, VersionReviewPage } from "@/features/admin/documents";
import { AuditPage, PolicyChangeDetailPage, PolicyChangesPage, UsersPage } from "@/features/admin/policy";
import { AdminOverviewPage, AdminSchemesPage, RuleReviewsPage, SchemeEditPage } from "@/features/admin/schemes";
import { ForgotPasswordPage, LandingPage, LoginPage, NotFoundPage, PrivacyPage, RegisterPage } from "@/features/auth/pages";
import { ChatPage } from "@/features/chat/ChatPage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { ProfileWizard } from "@/features/profile/ProfileWizard";
import { SavedPage, SchemeDetailPage, SchemeListPage } from "@/features/schemes/pages";
import { SettingsPage } from "@/features/settings/SettingsPage";

const STAFF = ["ADMIN", "CONTENT_MANAGER"];
const ADMIN = ["ADMIN"];

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<CitizenShell />}>
        <Route index element={<LandingPage />} />
        <Route path="login" element={<GuestOnly><LoginPage /></GuestOnly>} />
        <Route path="register" element={<GuestOnly><RegisterPage /></GuestOnly>} />
        <Route path="forgot-password" element={<ForgotPasswordPage />} />
        <Route path="privacy" element={<PrivacyPage />} />
        <Route path="schemes" element={<SchemeListPage />} />
        <Route path="schemes/:id" element={<SchemeDetailPage />} />
        <Route path="dashboard" element={<RequireAuth><DashboardPage /></RequireAuth>} />
        <Route path="profile/setup" element={<RequireAuth><ProfileWizard mode="setup" /></RequireAuth>} />
        <Route path="profile" element={<RequireAuth><ProfileWizard mode="edit" /></RequireAuth>} />
        <Route path="saved" element={<RequireAuth><SavedPage /></RequireAuth>} />
        <Route path="assistant" element={<RequireAuth><ChatPage /></RequireAuth>} />
        <Route path="assistant/:sessionId" element={<RequireAuth><ChatPage /></RequireAuth>} />
        <Route path="settings" element={<RequireAuth><SettingsPage /></RequireAuth>} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
      <Route path="admin" element={<RequireAuth roles={STAFF}><AdminShell /></RequireAuth>}>
        <Route index element={<AdminOverviewPage />} />
        <Route path="schemes" element={<AdminSchemesPage />} />
        <Route path="schemes/:id" element={<SchemeEditPage />} />
        <Route path="documents" element={<DocumentsPage />} />
        <Route path="document-versions/:id" element={<VersionReviewPage />} />
        <Route path="policy-changes" element={<PolicyChangesPage />} />
        <Route path="policy-changes/:id" element={<PolicyChangeDetailPage />} />
        <Route path="rules" element={<RuleReviewsPage />} />
        <Route path="audit" element={<RequireAuth roles={ADMIN}><AuditPage /></RequireAuth>} />
        <Route path="users" element={<RequireAuth roles={ADMIN}><UsersPage /></RequireAuth>} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <LanguageProvider>
        <AuthProvider>
          <VocabProvider>
            <ToastProvider>
              <AppRoutes />
            </ToastProvider>
          </VocabProvider>
        </AuthProvider>
      </LanguageProvider>
    </BrowserRouter>
  );
}
