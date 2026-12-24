import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { getJson, type Page } from "./api";

type Order = { id: number; external_id: string; order_date: string; status: string; customer: string; region: string; total: string };
const PAGE_SIZE = 25;
const empty = { search: "", status: "", region: "", date_from: "", date_to: "" };

export default function Orders({ canPickRegion }: { canPickRegion: boolean }) {
  const [filters, setFilters] = useState(empty);
  const [ordering, setOrdering] = useState("-order_date");
  const [page, setPage] = useState(1);

  const params = new URLSearchParams({ ordering, page: String(page) });
  Object.entries(filters).forEach(([key, value]) => value && params.set(key, value));

  const { data, error, isFetching } = useQuery({
    queryKey: ["orders", params.toString()],
    queryFn: () => getJson<Page<Order>>(`/api/orders/?${params}`),
    placeholderData: keepPreviousData,
  });
  const regions = useQuery({
    queryKey: ["regions"],
    queryFn: () => getJson<Page<{ id: number; name: string }>>("/api/regions/"),
    enabled: canPickRegion,
  });

  const set = (key: keyof typeof empty, value: string) => { setFilters({ ...filters, [key]: value }); setPage(1); };
  const sortable = (label: string, field: string) => (
    <th aria-sort={ordering === field ? "ascending" : ordering === `-${field}` ? "descending" : "none"}>
      <button onClick={() => { setOrdering(ordering === field ? `-${field}` : field); setPage(1); }}>
        {label} {ordering === field ? "▲" : ordering === `-${field}` ? "▼" : ""}
      </button>
    </th>
  );
  const pages = Math.max(1, Math.ceil((data?.count ?? 0) / PAGE_SIZE));

  return (
    <section className="card">
      {isFetching && <small>Updating…</small>}
      <div className="filters">
        <input placeholder="Order ID" aria-label="Order ID" value={filters.search} maxLength={64} onChange={(e) => set("search", e.target.value)} />
        <select aria-label="Status" value={filters.status} onChange={(e) => set("status", e.target.value)}>
          <option value="">All statuses</option>
          {["pending", "completed", "cancelled"].map((s) => <option key={s}>{s}</option>)}
        </select>
        {canPickRegion && (
          <select aria-label="Region" value={filters.region} onChange={(e) => set("region", e.target.value)}>
            <option value="">All regions</option>
            {regions.data?.results.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        )}
        <label>From <input type="date" value={filters.date_from} onChange={(e) => set("date_from", e.target.value)} /></label>
        <label>To <input type="date" value={filters.date_to} onChange={(e) => set("date_to", e.target.value)} /></label>
      </div>
      {error && <p role="alert">{error.message}</p>}
      <div className="scroll">
        <table>
          <thead>
            <tr>{sortable("Order ID", "external_id")}{sortable("Date", "order_date")}<th>Customer</th><th>Region</th><th>Status</th><th className="num">Total</th></tr>
          </thead>
          <tbody>
            {data?.results.map((o) => (
              <tr key={o.id}><td>{o.external_id}</td><td>{o.order_date}</td><td>{o.customer}</td><td>{o.region}</td><td><span className={`pill ${o.status}`}>{o.status}</span></td><td className="num">{Number(o.total).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      {data?.count === 0 && <p>No orders match.</p>}
      <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
      <span> Page {page} of {pages} ({data?.count ?? 0} orders) </span>
      <button disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
    </section>
  );
}
