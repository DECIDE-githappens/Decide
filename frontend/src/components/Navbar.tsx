import { Link, useLocation } from 'react-router-dom';
import { LayoutDashboard, ListTodo, FileBarChart} from 'lucide-react';

export default function Navbar() {
  const location = useLocation();

  const navItems = [
    { name: 'Overview', path: '/', icon: LayoutDashboard },
    { name: 'All Decisions', path: '/decisions', icon: ListTodo },
    { name: 'Reports', path: '/reports', icon: FileBarChart },
  ];

  return (
    <nav className="bg-[#111827] text-white flex items-center justify-between px-6 py-4 shadow-sm">
      <div className="flex items-center space-x-8">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">DECIDE</h1>
          <p className="text-[#DFF8F7] text-xs mt-0.5 uppercase tracking-wide">Autonomous Operations</p>
        </div>

        <div className="hidden md:flex space-x-2">
          {navItems.map((item) => {
            const isActive =
              location.pathname === item.path ||
              (item.path !== '/' && location.pathname.startsWith(item.path));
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

      <div className="flex items-center space-x-4">
        <button className="ml-2">
          <div className="w-8 h-8 rounded-full bg-[#10B7B5] flex items-center justify-center font-bold text-white shadow-sm border border-gray-700">
            EX
          </div>
        </button>
      </div>
    </nav>
  );
}
