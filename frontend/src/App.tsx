import { useEffect } from "react";
import {
  BrowserRouter,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";

import { AppShell } from "./components/layout/AppShell";
import { ClaimHistoryProvider } from "./context/ClaimHistoryContext";
import { DashboardPage } from "./pages/DashboardPage";
import { HistoryPage } from "./pages/HistoryPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { ResultsPage } from "./pages/ResultsPage";
import { ReviewPage } from "./pages/ReviewPage";
import { SubmitClaimPage } from "./pages/SubmitClaimPage";

function ScrollToTop() {
  const location = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
  }, [location.pathname]);
  return null;
}

export function App() {
  return (
    <BrowserRouter>
      <ClaimHistoryProvider>
        <ScrollToTop />
        <AppShell>
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/claims/new" element={<SubmitClaimPage />} />
            <Route path="/claims/:claimId" element={<ResultsPage />} />
            <Route path="/claims/:claimId/review" element={<ReviewPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </AppShell>
      </ClaimHistoryProvider>
    </BrowserRouter>
  );
}
