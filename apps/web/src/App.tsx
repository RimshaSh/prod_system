import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { useAuth } from "./lib/auth";
import AuthPage from "./features/auth/AuthPage";
import DashboardPage from "./features/dashboard/DashboardPage";
import IncidentsPage from "./features/incidents/IncidentsPage";
import IncidentDetailPage from "./features/incidents/IncidentDetailPage";
import ServicesPage from "./features/services/ServicesPage";
import MyActionsPage from "./features/action-items/MyActionsPage";
import UsersPage from "./features/users/UsersPage";

function RequireAuth() {
  const { user, loading } = useAuth();
  if (loading) return <p className="p-6">Loading…</p>;
  if (!user) return <Navigate to="/login" replace />;
  return <Outlet />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="incidents" element={<IncidentsPage />} />
          <Route path="incidents/:id" element={<IncidentDetailPage />} />
          <Route path="services" element={<ServicesPage />} />
          <Route path="my-actions" element={<MyActionsPage />} />
          <Route path="admin/users" element={<UsersPage />} />
          <Route path="*" element={<h1 className="text-2xl">Not found</h1>} />
        </Route>
      </Route>
    </Routes>
  );
}
