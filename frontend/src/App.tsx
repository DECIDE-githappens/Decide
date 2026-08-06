import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { Navbar } from './components/Navbar';
import { Resolve } from './pages/Resolve';
import { Reports } from './pages/Reports';

export const App: React.FC = () => {
  return (
    <Router>
      <div className="min-h-screen bg-[#F7F9FB] flex flex-col">
        <Navbar />
        <main className="flex-1">
          <Routes>
            <Route path="/" element={<Navigate to="/decisions/DEC-101/resolve" replace />} />
            <Route path="/decisions/:decision_id/resolve" element={<Resolve />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/queue" element={<Navigate to="/decisions/DEC-101/resolve" replace />} />
            <Route path="/dashboard" element={<Navigate to="/decisions/DEC-101/resolve" replace />} />
            <Route path="*" element={<Navigate to="/decisions/DEC-101/resolve" replace />} />
          </Routes>
        </main>
      </div>
    </Router>
  );
};

export default App;
