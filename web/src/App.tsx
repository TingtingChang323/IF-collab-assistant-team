import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { CodebookChanges } from "@/pages/CodebookChanges";
import { CodebookPage } from "@/pages/CodebookPage";
import { CompareDiscussions } from "@/pages/CompareDiscussions";
import { Home } from "@/pages/Home";
import { NewAnalysis } from "@/pages/NewAnalysis";
import { SessionRoute } from "@/pages/session/SessionPage";

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<Home />} />
        <Route path="/compare" element={<CompareDiscussions />} />
        <Route path="/new" element={<NewAnalysis />} />
        <Route path="/sessions/:id" element={<SessionRoute />} />
        <Route path="/codebook" element={<CodebookPage />} />
        <Route path="/codebook/changes" element={<CodebookChanges />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
