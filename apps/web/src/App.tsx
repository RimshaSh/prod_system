import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";

function Placeholder({ title }: { title: string }) {
  return <h1 className="text-2xl font-semibold">{title}</h1>;
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Placeholder title="Dashboard" />} />
        <Route path="incidents" element={<Placeholder title="Incidents" />} />
        <Route path="services" element={<Placeholder title="Services" />} />
        <Route path="*" element={<Placeholder title="Not found" />} />
      </Route>
    </Routes>
  );
}
