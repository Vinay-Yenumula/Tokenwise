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

type ImportResult = {
  counts: Record<string, unknown>;
  billing_month: string;
  updated_files?: string[];
  reused_files?: string[];
};

function fileList(keys: string[] | undefined): string {
  return keys && keys.length ? keys.join(", ") : "none";
}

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
    const form = event.currentTarget;
    const data = new FormData();
    for (const [name] of FIELDS) {
      const input = form.elements.namedItem(name) as HTMLInputElement | null;
      const file = input?.files?.[0];
      if (file && file.size > 0) {
        data.append(name, file);
      }
    }
    if (![...data.keys()].length) {
      setError("Select at least one CSV file to import.");
      setBusy(false);
      return;
    }
    try {
      const result = (await api.importFiles(data)) as ImportResult;
      setCounts(result.counts);
      setMessage(
        `Imported ${result.billing_month}. Updated: ${fileList(result.updated_files)}. Reused: ${fileList(result.reused_files)}.`,
      );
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
      const result = (await api.importSample()) as ImportResult;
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
        Upload all 7 CSVs for a new billing month, or upload just the 1–2 files you want to change for an existing
        month and the rest will keep their previously imported data. Bad rows are classified and listed; they do not
        stop the import.
      </p>
      <form className="upload-grid" onSubmit={onSubmit}>
        {FIELDS.map(([name, label]) => (
          <label key={name}>
            {label}
            <input type="file" name={name} accept=".csv,text/csv" />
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
