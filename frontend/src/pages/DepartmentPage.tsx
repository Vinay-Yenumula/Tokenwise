import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, DepartmentDetail } from "../api";

function Chart({ detail }: { detail: DepartmentDetail }) {
  const width = 720;
  const height = 260;
  const pad = 36;
  const budget = Number(detail.budget_usd) || 0;
  const values = detail.daily_running.map((row) => Number(row.running_charge_unrounded) || 0);
  const maxY = Math.max(budget, ...values, 1);
  const points = values
    .map((value, index) => {
      const x = pad + (index / Math.max(values.length - 1, 1)) * (width - pad * 2);
      const y = height - pad - (value / maxY) * (height - pad * 2);
      return `${x},${y}`;
    })
    .join(" ");
  const budgetY = budget ? height - pad - (budget / maxY) * (height - pad * 2) : null;
  const breachIndex = detail.daily_running.findIndex((row) => row.date === detail.breach_date);

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="chart" role="img" aria-label="Running charge against budget">
      <line x1={pad} y1={height - pad} x2={width - pad} y2={height - pad} stroke="#c5d0dc" />
      <line x1={pad} y1={pad} x2={pad} y2={height - pad} stroke="#c5d0dc" />
      {budgetY !== null && (
        <>
          <line x1={pad} y1={budgetY} x2={width - pad} y2={budgetY} stroke="#b45309" strokeDasharray="6 4" />
          <text x={width - pad} y={budgetY - 6} textAnchor="end" fontSize="11" fill="#b45309">
            Budget ${detail.budget_usd}
          </text>
        </>
      )}
      <polyline fill="none" stroke="#0f4c81" strokeWidth="2.5" points={points} />
      {breachIndex >= 0 && (
        <circle
          cx={pad + (breachIndex / Math.max(values.length - 1, 1)) * (width - pad * 2)}
          cy={height - pad - (values[breachIndex] / maxY) * (height - pad * 2)}
          r="5"
          fill="#b91c1c"
        />
      )}
    </svg>
  );
}

export default function DepartmentPage() {
  const { code = "" } = useParams();
  const [detail, setDetail] = useState<DepartmentDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .department(code)
      .then(setDetail)
      .catch((err: Error) => setError(err.message));
  }, [code]);

  const breachLabel = useMemo(() => detail?.breach_date || "Did not breach", [detail]);

  if (error) return <p className="error">{error}</p>;
  if (!detail) return <p className="muted">Loading department…</p>;

  return (
    <>
      <p>
        <Link to="/">← Dashboard</Link>
      </p>
      <section className="kpis">
        <article>
          <p>{detail.department_name}</p>
          <strong>{detail.department_code}</strong>
        </article>
        <article>
          <p>Total charge</p>
          <strong>${detail.total_charge_usd}</strong>
        </article>
        <article>
          <p>Budget</p>
          <strong>{detail.budget_usd ? `$${detail.budget_usd}` : "No budget"}</strong>
        </article>
        <article>
          <p>Breach date</p>
          <strong>{breachLabel}</strong>
        </article>
      </section>

      <section className="card">
        <h2>Running charge against budget</h2>
        <p className="muted">
          Direct cost accumulates by UTC date. The platform-fee share builds evenly across the month. The red marker is
          the first day the unrounded running charge exceeded the budget.
        </p>
        <Chart detail={detail} />
        <div className="table-wrap compact">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Day cost</th>
                <th>Running direct</th>
                <th>Running fee</th>
                <th>Running charge</th>
                <th>Over budget</th>
              </tr>
            </thead>
            <tbody>
              {detail.daily_running.map((row) => (
                <tr key={row.date} className={row.date === detail.breach_date ? "breach" : ""}>
                  <td>{row.date}</td>
                  <td>${row.direct_cost_usd}</td>
                  <td>${row.running_direct_usd}</td>
                  <td>${row.running_fee_usd}</td>
                  <td>${row.running_charge_usd}</td>
                  <td>{row.over_budget ? "Yes" : "No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="split">
        <section className="card">
          <h2>Cost by user</h2>
          <table>
            <thead>
              <tr>
                <th>User</th>
                <th>Cost</th>
              </tr>
            </thead>
            <tbody>
              {detail.cost_by_user.map((row) => (
                <tr key={row.user_email}>
                  <td>{row.user_email}</td>
                  <td>${row.cost_usd}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section className="card">
          <h2>Cost by model</h2>
          <table>
            <thead>
              <tr>
                <th>Model</th>
                <th>Cost</th>
              </tr>
            </thead>
            <tbody>
              {detail.cost_by_model.map((row) => (
                <tr key={row.model}>
                  <td>{row.model}</td>
                  <td>${row.cost_usd}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </>
  );
}
