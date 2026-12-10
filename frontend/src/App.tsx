import type { ReactNode } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Shell } from "./components/Shell";
import { Loading, PageHeader, ToastProvider } from "./components/ui";
import { SessionProvider, useSession } from "./lib/session";
import Account from "./pages/Account";
import Admin from "./pages/Admin";
import { ApplicationDetail, ApplicationList } from "./pages/Applications";
import Batch from "./pages/Batch";
import ModelPage from "./pages/Model";
import MonitoringPage from "./pages/Monitoring";
import NewAssessment from "./pages/NewAssessment";
import Operations from "./pages/Operations";
import Overview from "./pages/Overview";
import SignIn from "./pages/SignIn";

function Protected({ children, admin }: { children: ReactNode; admin?: boolean }) {
  const { user, loading } = useSession();
  const location = useLocation();
  if (loading) return <Loading label="Opening Risk Review" />;
  if (!user) return <Navigate to="/signin" replace state={{ from: location.pathname + location.search }} />;
  if (admin && user.role !== "admin") return <Shell><NotAllowed /></Shell>;
  return <Shell>{children}</Shell>;
}

function NotAllowed() {
  return <PageHeader title="Administrators only">Ask an administrator for access. <Link to="/" className="font-medium text-heading underline underline-offset-4">Back to overview</Link></PageHeader>;
}

function NotFound() {
  return <PageHeader title="Page not found">That address doesn't match a page. <Link to="/" className="font-medium text-heading underline underline-offset-4">Back to overview</Link></PageHeader>;
}

export default function App() {
  return (
    <BrowserRouter>
      <SessionProvider>
        <ToastProvider>
          <Routes>
            <Route path="/signin" element={<SignIn />} />
            <Route path="/" element={<Protected><Overview /></Protected>} />
            <Route path="/new" element={<Protected><NewAssessment /></Protected>} />
            <Route path="/applications" element={<Protected><ApplicationList /></Protected>} />
            <Route path="/applications/:id" element={<Protected><ApplicationDetail /></Protected>} />
            <Route path="/batch" element={<Protected><Batch /></Protected>} />
            <Route path="/monitoring" element={<Protected><MonitoringPage /></Protected>} />
            <Route path="/model" element={<Protected><ModelPage /></Protected>} />
            <Route path="/admin" element={<Protected admin><Admin /></Protected>} />
            <Route path="/operations" element={<Protected admin><Operations /></Protected>} />
            <Route path="/account" element={<Protected><Account /></Protected>} />
            <Route path="*" element={<Protected><NotFound /></Protected>} />
          </Routes>
        </ToastProvider>
      </SessionProvider>
    </BrowserRouter>
  );
}
