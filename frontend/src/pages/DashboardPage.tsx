import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, DepartmentRow } from "../api";

function money(value: string) {
  return value ? `$${value}` : "—";
}

function Status({ value }: { value: string }) {
  const key = value.toLowerCase().replace(/\s+/g, "-") || "none";
  return <span className={`badge ${key}`}>{value || "—"}</span>;
}

export default function DashboardPage() {
  const [rows, setRows] = useState<DepartmentRow[]>([]);
  const [unallocated, setUnallocated] = useState<DepartmentRow | null>(null);
  const [totals, setTotals] = useState({ grand: "", fee: "", unalloc: "", direct: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .departments()
      .then((data) => {
        setRows(data.departments);
        setUnallocated(data.unallocated);
        setTotals({
          grand: data.grand_total_usd,
          fee: data.platform_fee_allocated_usd,
          unalloc: data.unallocated_direct_cost_usd,
          direct: data.total_direct_cost_usd,
        });
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="muted">Loading chargeback…</p>;
  if (error) {
    return (
      <section className="card">
        <h2>No month imported yet</h2>
        <p className="muted">{error}</p>
        <Link className="button" to="/import">
          Upload the month’s files
        </Link>
      </section>
    );
  }

  const maxCharge = Math.max(...rows.map((row) => Number(row.total_charge_usd) || 0), 1);

  return (
    <>
      <section className="kpis">
        <article>
          <p>Grand total</p>
          <strong>{money(totals.grand)}</strong>
        </article>
        <article>
          <p>Direct cost</p>
          <strong>{money(totals.direct)}</strong>
        </article>
        <article>
          <p>Platform fee</p>
          <strong>{money(totals.fee)}</strong>
        </article>
        <article>
          <p>Unallocated</p>
          <strong>{money(totals.unalloc)}</strong>
        </article>
      </section>

      <section className="card">
        <div className="card-head">
          <h2>Department chargeback</h2>
          <a className="button secondary" href="/api/exports/chargeback.csv">
            Download CSV
          </a>
        </div>
        <div className="bars">
          {rows.map((row) => (
            <div key={row.department_code} className="bar-row">
              <span>{row.department_code}</span>
              <div className="bar-track">
                <div
                  className={`bar-fill ${row.status.toLowerCase().replace(/\s+/g, "-")}`}
                  style={{ width: `${((Number(row.total_charge_usd) || 0) / maxCharge) * 100}%` }}
                />
              </div>
              <span>{money(row.total_charge_usd)}</span>
            </div>
          ))}
        </div>
        <p className="scroll-hint">Swipe the table sideways to see every column.</p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Department</th>
                <th>Direct cost</th>
                <th>Fee share</th>
                <th>Total charge</th>
                <th>Budget</th>
                <th>% used</th>
                <th>Status</th>
                <th>Breach date</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.department_code}>
                  <td>
                    <Link to={`/departments/${row.department_code}`}>
                      {row.department_code} · {row.department_name}
                    </Link>
                  </td>
                  <td>{money(row.direct_cost_usd)}</td>
                  <td>{money(row.platform_share_usd)}</td>
                  <td>{money(row.total_charge_usd)}</td>
                  <td>{money(row.budget_usd)}</td>
                  <td>{row.pct_of_budget ? `${row.pct_of_budget}%` : "—"}</td>
                  <td>
                    <Status value={row.status} />
                  </td>
                  <td>{row.breach_date || "—"}</td>
                </tr>
              ))}
              {unallocated && (
                <tr>
                  <td>UNALLOCATED · Unallocated</td>
                  <td>{money(unallocated.direct_cost_usd)}</td>
                  <td>{money(unallocated.platform_share_usd)}</td>
                  <td>{money(unallocated.total_charge_usd)}</td>
                  <td>—</td>
                  <td>—</td>
                  <td>—</td>
                  <td>—</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
