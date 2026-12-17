import { useEffect } from "react";
import {
  BrowserRouter,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";

import { AppShell } from "./components/layout/AppShell";
import { ClaimHistoryProvider } from "./context/ClaimHistoryContext";
import { ThemeProvider } from "./context/ThemeContext";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { DashboardPage } from "./pages/DashboardPage";
import { HistoryPage } from "./pages/HistoryPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ResultsPage } from "./pages/ResultsPage";
import { ReviewPage } from "./pages/ReviewPage";
import { ReviewQueuePage } from "./pages/ReviewQueuePage";
import { SubmitClaimPage } from "./pages/SubmitClaimPage";

function ScrollToTop() {
  const location = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
  }, [location.pathname]);
  return null;
}

export function App() {
  return <AuthProvider><AuthenticatedApp /></AuthProvider>;
}

function AuthenticatedApp() {
  const { user, loading } = useAuth();
  return (
    <ThemeProvider>
      <BrowserRouter>
        <ClaimHistoryProvider key={loading ? "loading" : user?.user_id ?? "guest"}>
          <ScrollToTop />
          <AppShell>
            <Routes>
              <Route path="/" element={<DashboardPage />} />
              <Route path="/claims/new" element={<SubmitClaimPage />} />
              <Route path="/decision" element={<ResultsPage />} />
              <Route path="/claims/:claimId" element={<ResultsPage />} />
              <Route path="/claims/:claimId/review" element={<ReviewPage />} />
              <Route path="/review" element={<ReviewQueuePage />} />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="/profile" element={<ProfilePage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </AppShell>
        </ClaimHistoryProvider>
      </BrowserRouter>
    </ThemeProvider>
  );
}
