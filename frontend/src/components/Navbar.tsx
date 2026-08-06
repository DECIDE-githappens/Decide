import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ShieldCheck, LayoutDashboard, ListFilter, FileBarChart, Sparkles } from 'lucide-react';

export const Navbar: React.FC = () => {
  const location = useLocation();

  return (
    <header className="bg-white border-b border-[#E8EDF2] sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          {/* Logo & Brand */}
          <div className="flex items-center space-x-3">
            <Link to="/" className="flex items-center space-x-2.5 group">
              <div className="w-9 h-9 rounded-lg bg-[#10B7B5] flex items-center justify-center text-white shadow-sm group-hover:bg-[#0D8F8D] transition-colors">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div>
                <span className="font-bold text-lg text-slate-900 tracking-tight">DECIDE</span>
                <span className="ml-2 text-xs font-semibold uppercase tracking-wider bg-teal-50 text-[#0D8F8D] px-2 py-0.5 rounded border border-[#10B7B5]/30">
                  Governance
                </span>
              </div>
            </Link>
          </div>

          {/* Navigation Links */}
          <nav className="flex items-center space-x-1 sm:space-x-4">
            <Link
              to="/dashboard"
              className={`flex items-center space-x-1.5 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                location.pathname === '/dashboard'
                  ? 'bg-slate-100 text-slate-900 font-semibold'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
              }`}
            >
              <LayoutDashboard className="w-4 h-4 text-slate-500" />
              <span>Dashboard</span>
            </Link>

            <Link
              to="/queue"
              className={`flex items-center space-x-1.5 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                location.pathname === '/queue'
                  ? 'bg-slate-100 text-slate-900 font-semibold'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
              }`}
            >
              <ListFilter className="w-4 h-4 text-slate-500" />
              <span>Pending Queue</span>
            </Link>

            <Link
              to="/reports"
              className={`flex items-center space-x-1.5 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                location.pathname === '/reports'
                  ? 'bg-teal-50 text-[#0D8F8D] font-semibold border border-[#10B7B5]/30'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
              }`}
            >
              <FileBarChart className="w-4 h-4 text-slate-500" />
              <span>Reports</span>
            </Link>

            {location.pathname.includes('/resolve') && (
              <span className="flex items-center space-x-1.5 px-3 py-1.5 rounded-md text-sm font-semibold bg-teal-50 text-[#0D8F8D] border border-[#10B7B5]">
                <Sparkles className="w-4 h-4 text-[#10B7B5]" />
                <span>AI Workbench</span>
              </span>
            )}
          </nav>
        </div>
      </div>
    </header>
  );
};
