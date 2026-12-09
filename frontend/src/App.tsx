import { Routes, Route } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { ErrorBoundary } from "@/components/common/ErrorBoundary";
import { Dashboard } from "@/pages/Dashboard";
import { DocumentLibrary } from "@/pages/DocumentLibrary";
import { DocumentDetails } from "@/pages/DocumentDetails";
import { Chat } from "@/pages/Chat";
import { ConversationHistory } from "@/pages/ConversationHistory";
import { ConversationDetail } from "@/pages/ConversationDetail";
import { Settings } from "@/pages/Settings";

export default function App() {
  return (
    <ErrorBoundary>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/"                        element={<Dashboard />} />
          <Route path="/documents"               element={<DocumentLibrary />} />
          <Route path="/documents/:id"           element={<DocumentDetails />} />
          <Route path="/chat"                    element={<Chat />} />
          <Route path="/conversations"           element={<ConversationHistory />} />
          <Route path="/conversations/:id"       element={<ConversationDetail />} />
          <Route path="/settings"                element={<Settings />} />
        </Route>
      </Routes>
    </ErrorBoundary>
  );
}
