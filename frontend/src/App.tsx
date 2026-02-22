import { BrowserRouter, Routes, Route, Link } from "react-router-dom";
import DashboardPage from "./pages/DashboardPage";
import UploadPage from "./pages/UploadPage";
import ProcessingPage from "./pages/ProcessingPage";
import ResultsPage from "./pages/ResultsPage";

function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-stone-950 text-stone-100">
        <nav className="border-b border-stone-700 px-6 py-4">
          <div className="flex items-center gap-6">
            <Link to="/" className="text-lg font-semibold text-amber-400">
              VRP Optimizer
            </Link>
            <Link to="/" className="text-stone-400 hover:text-stone-200">
              Dashboard
            </Link>
            <Link to="/upload" className="text-stone-400 hover:text-stone-200">
              New problem
            </Link>
          </div>
        </nav>
        <main className="mx-auto max-w-7xl px-6 py-8">
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/upload" element={<UploadPage />} />
            <Route path="/problems/:problemId" element={<ProcessingPage />} />
            <Route path="/solutions/:solutionId" element={<ResultsPage />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
