import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { getJson, logout, refresh, setOnExpired, type User } from "./api";
import Dashboard from "./Dashboard";
import Kpis from "./Kpis";
import Login from "./Login";
import Orders from "./Orders";
import Reports from "./Reports";
import Upload from "./Upload";

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [view, setView] = useState("overview");
  const queryClient = useQueryClient();

  const loadUser = async () => setUser(await getJson<User>("/api/auth/me/"));
  const clear = () => { queryClient.clear(); setView("overview"); setUser(null); }; // never show the last user's data

  useEffect(() => {
    setOnExpired(clear);
    refresh()
      .then((ok) => (ok ? loadUser() : undefined))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="boot">Loading…</p>;
  if (!user) return <Login onSuccess={loadUser} />;

  const views = [["overview", "Overview"], ["analytics", "Analytics"], ["orders", "Orders"],
    ...(user.role !== "manager" ? [["upload", "Import data"]] : []), ["reports", "Reports"]];
  const title = views.find(([id]) => id === view)?.[1] ?? "Overview";

  return (
    <div className="shell">
      <aside>
        <p className="brand">Salesboard</p>
        <nav>
          {views.map(([id, label]) => (
            <button key={id} aria-current={view === id ? "page" : undefined} onClick={() => setView(id)}>{label}</button>
          ))}
        </nav>
        <div className="me">
          <strong>{user.username}</strong>
          <small>{user.role}</small>
          <button onClick={() => logout().then(clear)}>Log out</button>
        </div>
      </aside>
      <main>
        <h1>{title}</h1>
        {/* Sections stay mounted so filters and upload progress survive switching. */}
        <div id="overview" hidden={view !== "overview"}><Kpis /></div>
        {view === "analytics" && <Dashboard />}
        <div id="orders" hidden={view !== "orders"}><Orders canPickRegion={user.role !== "analyst"} /></div>
        {user.role !== "manager" && <div id="upload" hidden={view !== "upload"}><Upload /></div>}
        <div id="reports" hidden={view !== "reports"}><Reports canPickRegion={user.role !== "analyst"} /></div>
      </main>
    </div>
  );
}
