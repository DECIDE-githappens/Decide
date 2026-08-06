import { Link, useLocation } from 'react-router-dom';
import { LayoutDashboard, ListTodo, AlertTriangle, FileBarChart, Bell, Filter, Calendar } from 'lucide-react';

export default function Navbar() {
  const location = useLocation();

  const navItems = [
    { name: 'Overview', path: '/', icon: LayoutDashboard },
    { name: 'All Decisions', path: '/decisions', icon: ListTodo },
    { name: 'Bottlenecks', path: '/bottlenecks', icon: AlertTriangle },
    { name: 'Reports', path: '/reports', icon: FileBarChart },
  ];

  return (
    <nav className="bg-[#111827] text-white flex items-center justify-between px-6 py-4 shadow-sm">
      {/* Left: Logo */}
      <div className="flex items-center space-x-8">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">DECIDE</h1>
          <p className="text-[#DFF8F7] text-xs mt-0.5 uppercase tracking-wide">Autonomous Operations</p>
        </div>
        
        {/* Center: Navigation Links */}
        <div className="hidden md:flex space-x-2">
          {navItems.map((item) => {
            const isActive = location.pathname === item.path || (item.path !== '/' && location.pathname.startsWith(item.path));
            const Icon = item.icon;
            return (
              <Link
                key={item.name}
                to={item.path}
                className={`flex items-center px-4 py-2 rounded-md transition-colors ${
                  isActive 
                    ? 'bg-[#10B7B5] text-white' 
                    : 'text-[#DFF8F7] hover:bg-gray-800'
                }`}
              >
                <Icon className="w-4 h-4 mr-2" />
                <span className="font-medium text-sm">{item.name}</span>
              </Link>
            );
          })}
        </div>
      </div>

      {/* Right: Controls & Profile */}
      <div className="flex items-center space-x-4">
        <button className="flex items-center space-x-2 text-gray-300 hover:text-white px-3 py-1.5 rounded-md hover:bg-gray-800 transition-colors">
          <Calendar className="w-4 h-4" />
          <span className="text-sm">Today</span>
        </button>
        <button className="flex items-center space-x-2 text-gray-300 hover:text-white px-3 py-1.5 rounded-md hover:bg-gray-800 transition-colors">
          <Filter className="w-4 h-4" />
          <span className="text-sm">Filters</span>
        </button>
        
        <div className="h-6 w-px bg-gray-700 mx-2"></div>
        
        <button className="text-gray-300 hover:text-white relative p-1.5 rounded-full hover:bg-gray-800 transition-colors">
          <Bell className="w-5 h-5" />
          <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-red-500 rounded-full border-2 border-[#111827]"></span>
        </button>
        
        <button className="ml-2">
          <div className="w-8 h-8 rounded-full bg-[#10B7B5] flex items-center justify-center font-bold text-white shadow-sm border border-gray-700">
            EX
          </div>
        </button>
      </div>
    </nav>
  );
}
