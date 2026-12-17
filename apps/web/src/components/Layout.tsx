import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../lib/auth";

export default function Layout() {
  const { user, logout } = useAuth();
  const links = [
    { to: "/", label: "Dashboard", end: true },
    { to: "/incidents", label: "Incidents" },
    { to: "/services", label: "Services" },
    ...(user && user.role !== "VIEWER" ? [{ to: "/my-actions", label: "My Actions" }] : []),
    ...(user?.role === "ADMIN" ? [{ to: "/admin/users", label: "Users" }] : []),
  ];
  return (
    <div className="min-h-screen">
      <header className="bg-slate-900 text-white">
        <nav className="mx-auto flex max-w-7xl items-center gap-6 px-4 py-3">
          <span className="font-bold">🚨 Incident Manager</span>
          {links.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.end}
              className={({ isActive }) => (isActive ? "font-semibold text-white" : "text-slate-300 hover:text-white")}
            >
              {l.label}
            </NavLink>
          ))}
          {user && (
            <div className="ml-auto flex items-center gap-3 text-sm">
              <span className="text-slate-300">
                {user.name} · {user.role}
              </span>
              <button onClick={() => void logout()} className="text-slate-300 hover:text-white">
                Log out
              </button>
            </div>
          )}
        </nav>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  );
}
