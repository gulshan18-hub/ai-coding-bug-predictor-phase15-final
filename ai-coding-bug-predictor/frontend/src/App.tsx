import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Analysis } from "./pages/Analysis";
import { Dashboard } from "./pages/Dashboard";
import { FileDetail } from "./pages/FileDetail";
import { Home } from "./pages/Home";
import { ModelPerformance } from "./pages/ModelPerformance";

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Home />} />
          <Route path="/analysis/:analysisId" element={<Analysis />} />
          <Route path="/analysis/:analysisId/dashboard" element={<Dashboard />} />
          <Route path="/files/:fileId" element={<FileDetail />} />
          <Route path="/model-performance" element={<ModelPerformance />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
