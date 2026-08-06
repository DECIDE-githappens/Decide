import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import Queue from './pages/Queue';

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="decisions" element={<Queue />} />
          <Route path="decisions/:decision_id/resolve" element={<div className="p-8">Resolve Page (Placeholder)</div>} />
        </Route>
      </Routes>
    </Router>
  );
}

export default App;
