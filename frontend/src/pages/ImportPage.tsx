import { FormEvent, useState } from "react";
import { api } from "../api";

const FIELDS = [
  ["usage_events", "Gateway log (usage_events.csv)"],
  ["price_sheet", "Price sheet"],
  ["model_aliases", "Model aliases"],
  ["users", "Users"],
  ["user_department_history", "User department history"],
  ["departments", "Departments"],
  ["projects", "Projects"],
] as const;

export default function ImportPage() {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [counts, setCounts] = useState<Record<string, unknown> | null>(null);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    const form = new FormData(event.currentTarget);
    try {
      const result = (await api.importFiles(form)) as { counts: Record<string, unknown>; billing_month: string };
      setCounts(result.counts);
      setMessage(`Imported ${result.billing_month}. Re-importing the same month replaces the previous result.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed");
    } finally {
      setBusy(false);
    }
  }

  async function loadSample() {
    setBusy(true);
    setError("");
    try {
      const result = (await api.importSample()) as { counts: Record<string, unknown>; billing_month: string };
      setCounts(result.counts);
      setMessage(`Imported the supplied sample pack for ${result.billing_month}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sample import failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card">
      <h2>Import a billing month</h2>
      <p className="muted">
        Upload the seven CSV files. Bad rows are classified and listed; they do not stop the import. Uploading the same
        month again replaces that month’s results.
      </p>
      <form className="upload-grid" onSubmit={onSubmit}>
        {FIELDS.map(([name, label]) => (
          <label key={name}>
            {label}
            <input type="file" name={name} accept=".csv,text/csv" required />
          </label>
        ))}
        <div className="actions">
          <button className="button" type="submit" disabled={busy}>
            {busy ? "Importing…" : "Import files"}
          </button>
          <button className="button secondary" type="button" onClick={loadSample} disabled={busy}>
            Import supplied sample pack
          </button>
        </div>
      </form>
      {message && <p className="ok">{message}</p>}
      {error && <p className="error">{error}</p>}
      {counts && (
        <pre className="counts">{JSON.stringify(counts, null, 2)}</pre>
      )}
    </section>
  );
}
