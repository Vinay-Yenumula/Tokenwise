import { useEffect, useState } from "react";
import { api, PriceRow } from "../api";

export default function PricesPage() {
  const [prices, setPrices] = useState<PriceRow[]>([]);
  const [byPeriod, setByPeriod] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .prices()
      .then((data) => {
        setPrices(data.prices);
        setByPeriod(data.cost_by_price_period_usd);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  if (error) return <p className="error">{error}</p>;
  if (!prices.length) return <p className="muted">Loading price sheet…</p>;

  return (
    <>
      <section className="card">
        <h2>Price sheet and applied periods</h2>
        <p className="muted">
          A price applies from its effective date until the next price for the same model. The applied dates are clipped
          to the billing month.
        </p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Model</th>
                <th>Effective from</th>
                <th>Applied from</th>
                <th>Applied to</th>
                <th>Input $/Mtok</th>
                <th>Cached $/Mtok</th>
                <th>Output $/Mtok</th>
                <th>Cost billed</th>
              </tr>
            </thead>
            <tbody>
              {prices.map((row) => (
                <tr key={`${row.model}-${row.effective_from}`}>
                  <td>{row.model}</td>
                  <td>{row.effective_from}</td>
                  <td>{row.applied_from || "Not in month"}</td>
                  <td>{row.applied_to || "—"}</td>
                  <td>{row.input_usd_per_mtok}</td>
                  <td>{row.cached_input_usd_per_mtok}</td>
                  <td>{row.output_usd_per_mtok}</td>
                  <td>${row.billed_cost_usd}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="card">
        <h2>Spend split by price period</h2>
        <table>
          <thead>
            <tr>
              <th>Period</th>
              <th>Cost</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(byPeriod).map(([period, cost]) => (
              <tr key={period}>
                <td>{period}</td>
                <td>${cost}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
