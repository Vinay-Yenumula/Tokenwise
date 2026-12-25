import { useEffect, useMemo, useState } from "react";
import { api, ExclusionRow } from "../api";

export default function QualityPage() {
  const [rows, setRows] = useState<ExclusionRow[]>([]);
  const [counts, setCounts] = useState<{
    excluded_rows: Record<string, number>;
    error_events: number;
    unpriced_events: Record<string, number>;
    unpriced_by_model: Record<string, number>;
    rows_in_file: number;
  } | null>(null);
  const [filter, setFilter] = useState("all");
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .exclusions()
      .then((data) => {
        setRows(data.rows);
        setCounts(data.counts);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  const visible = useMemo(() => {
    if (filter === "all") return rows;
    if (filter === "excluded" || filter === "unpriced" || filter === "error") {
      return rows.filter((row) => row.kind === filter);
    }
    return rows.filter((row) => row.reason === filter);
  }, [rows, filter]);

  if (error) return <p className="error">{error}</p>;
  if (!counts) return <p className="muted">Loading data quality…</p>;

  const excludedTotal = Object.values(counts.excluded_rows).reduce((a, b) => a + b, 0);
  const unpricedTotal = Object.values(counts.unpriced_events).reduce((a, b) => a + b, 0);

  return (
    <>
      <section className="kpis">
        <article>
          <p>Rows read</p>
          <strong>{counts.rows_in_file}</strong>
        </article>
        <article>
          <p>Excluded</p>
          <strong>{excludedTotal}</strong>
        </article>
        <article>
          <p>Error requests</p>
          <strong>{counts.error_events}</strong>
        </article>
        <article>
          <p>Unpriced</p>
          <strong>{unpricedTotal}</strong>
        </article>
      </section>

      <section className="card">
        <h2>Excluded rows by reason</h2>
        <div className="chips">
          {Object.entries(counts.excluded_rows).map(([reason, count]) => (
            <button key={reason} className="chip" onClick={() => setFilter(reason)}>
              {reason}: {count}
            </button>
          ))}
        </div>
        <h2>Unpriced requests</h2>
        <div className="chips">
          {Object.entries(counts.unpriced_events).map(([reason, count]) => (
            <button key={reason} className="chip" onClick={() => setFilter(reason)}>
              {reason}: {count}
            </button>
          ))}
          {Object.entries(counts.unpriced_by_model).map(([model, count]) => (
            <span key={model} className="chip static">
              {model}: {count}
            </span>
          ))}
        </div>
        <div className="actions" style={{ justifyContent: "flex-start" }}>
          <button className="button secondary" onClick={() => setFilter("all")}>
            Show all listed rows
          </button>
          <button className="button secondary" onClick={() => setFilter("excluded")}>
            Excluded only
          </button>
          <button className="button secondary" onClick={() => setFilter("unpriced")}>
            Unpriced only
          </button>
          <button className="button secondary" onClick={() => setFilter("error")}>
            Errors only
          </button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Row</th>
                <th>Kind</th>
                <th>Event</th>
                <th>Timestamp</th>
                <th>User</th>
                <th>Project</th>
                <th>Model</th>
                <th>Reason</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((row) => (
                <tr key={`${row.source_row_number}-${row.event_id}`}>
                  <td>{row.source_row_number}</td>
                  <td>{row.kind}</td>
                  <td>{row.event_id}</td>
                  <td>{row.timestamp}</td>
                  <td>{row.user_email}</td>
                  <td>{row.project_code}</td>
                  <td>{row.model}</td>
                  <td>{row.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
