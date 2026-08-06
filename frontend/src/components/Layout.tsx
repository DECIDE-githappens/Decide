import { Outlet } from 'react-router-dom';
import Navbar from './Navbar';

export default function Layout() {
  return (
    <div className="min-h-screen bg-[#F7F9FB] flex flex-col">
      <Navbar />
      <div className="flex-1 w-full overflow-x-hidden">
        <Outlet />
      </div>
    </div>
  );
}
