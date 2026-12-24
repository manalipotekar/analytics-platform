import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { getJson } from "./api";

type Kpi = { revenue: string; orders: number; average_order_value: string; growth_percent: number | null;
  growth_month: string; monthly: { month: string; revenue: number }[] };

const money = (value: number) => "₹" + value.toLocaleString("en-IN", { maximumFractionDigits: 0 });
const monthName = (iso: string) => new Date(iso).toLocaleString("en-GB", { month: "short", year: "2-digit" });

export default function Kpis() {
  const [hover, setHover] = useState<number | null>(null);
  const { data, error } = useQuery({ queryKey: ["kpis"], queryFn: () => getJson<Kpi>("/api/kpis/") });
  if (error) return <p role="alert">{error.message}</p>;
  if (!data) return <p>Loading KPIs…</p>;

  const max = Math.max(1, ...data.monthly.map((m) => m.revenue));
  const shown = data.monthly[hover ?? data.monthly.length - 1];
  const growth = data.growth_percent;

  return (
    <>
      <section className="hero">
        <div className="total">
          <span>Total revenue</span>
          <strong>{money(Number(data.revenue))}</strong>
          {shown && <span aria-live="polite">{monthName(shown.month)}: {money(shown.revenue)}</span>}
        </div>
        <div className="bars" role="group" aria-label="Revenue, last 12 months" onMouseLeave={() => setHover(null)}>
          {data.monthly.map((m, i) => (
            <button key={m.month} aria-label={`${monthName(m.month)}: ${money(m.revenue)}`}
              onMouseEnter={() => setHover(i)} onFocus={() => setHover(i)}>
              <i style={{ height: `calc((100% - 24px) * ${m.revenue / max})` }} />
              <small>{monthName(m.month).split(" ")[0]}</small>
            </button>
          ))}
        </div>
      </section>
      <dl className="stats">
        <div><dt>Completed orders</dt><dd>{data.orders.toLocaleString("en-IN")}</dd></div>
        <div><dt>Average order value</dt><dd>{money(Number(data.average_order_value))}</dd></div>
        <div><dt>Growth, {data.growth_month}</dt>
          <dd className={growth !== null && growth < 0 ? "down" : "up"}>{growth === null ? "n/a" : `${growth > 0 ? "+" : ""}${growth}%`}</dd></div>
      </dl>
    </>
  );
}
