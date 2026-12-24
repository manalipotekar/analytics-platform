import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch, download, getJson, type Page } from "./api";

type Report = { id: number; status: string; created_at: string };

export default function Reports({ canPickRegion }: { canPickRegion: boolean }) {
  const [filters, setFilters] = useState({ date_from: "", date_to: "", region: "" });
  const queryClient = useQueryClient();
  const set = (key: keyof typeof filters, value: string) => setFilters({ ...filters, [key]: value });

  const reports = useQuery({
    queryKey: ["reports"],
    queryFn: () => getJson<Page<Report>>("/api/reports/?page_size=5"),
    refetchInterval: (query) =>
      query.state.data?.results.some((r) => r.status === "pending" || r.status === "processing") ? 1500 : false,
  });
  const regions = useQuery({
    queryKey: ["regions"],
    queryFn: () => getJson<Page<{ id: number; name: string }>>("/api/regions/"),
    enabled: canPickRegion,
  });
  const create = useMutation({
    mutationFn: () =>
      apiFetch("/api/reports/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.fromEntries(Object.entries(filters).filter(([, v]) => v))),
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["reports"] }),
  });

  return (
    <section className="card">
      <p>Export order lines as a CSV. Leave the filters empty to include everything.</p>
      <div className="filters">
        <label>From <input type="date" value={filters.date_from} onChange={(e) => set("date_from", e.target.value)} /></label>
        <label>To <input type="date" value={filters.date_to} onChange={(e) => set("date_to", e.target.value)} /></label>
        {canPickRegion && (
          <select aria-label="Report region" value={filters.region} onChange={(e) => set("region", e.target.value)}>
            <option value="">All regions</option>
            {regions.data?.results.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        )}
        <button className="primary" disabled={create.isPending} onClick={() => create.mutate()}>Generate report</button>
      </div>
      {(create.error ?? reports.error) && <p role="alert">{(create.error ?? reports.error)!.message}</p>}
      <ul>
        {reports.data?.results.map((r) => (
          <li key={r.id}>
            <span>Report {r.id}</span> <span className={`pill ${r.status}`}>{r.status}</span>
            {r.status === "completed" && (
              <button onClick={() => download(`/api/reports/${r.id}/download/`, `report-${r.id}.csv`)}>
                Download report {r.id}
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
