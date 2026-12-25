import { NavLink, Route, Routes } from "react-router-dom";
import DashboardPage from "./pages/DashboardPage";
import DepartmentPage from "./pages/DepartmentPage";
import ImportPage from "./pages/ImportPage";
import QualityPage from "./pages/QualityPage";
import PricesPage from "./pages/PricesPage";

export default function App() {
  return (
    <div className="shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Kestrel Ridge Solutions</p>
          <h1>Tokenwise</h1>
        </div>
        <nav>
          <NavLink to="/" end>
            Dashboard
          </NavLink>
          <NavLink to="/import">Import</NavLink>
          <NavLink to="/quality">Data quality</NavLink>
          <NavLink to="/prices">Price sheet</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/import" element={<ImportPage />} />
          <Route path="/quality" element={<QualityPage />} />
          <Route path="/prices" element={<PricesPage />} />
          <Route path="/departments/:code" element={<DepartmentPage />} />
        </Routes>
      </main>
    </div>
  );
}
