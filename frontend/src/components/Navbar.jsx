import { Link, useNavigate } from 'react-router-dom';
import { LogOut, UserCog } from 'lucide-react';
import api from '../api';
import { BrandMark } from './LuminousUI';

export default function Navbar({ user }) {
  const nav = useNavigate();

  const handleLogout = async () => {
    const refresh = localStorage.getItem('refresh');
    if (refresh) {
      try {
        await api.post('/auth/logout/', { refresh });
      } catch {
        // Continue clearing local state
      }
    }
    localStorage.removeItem('access');
    localStorage.removeItem('refresh');
    nav('/login');
  };

  return (
    <nav className="bg-white/90 backdrop-blur-md border-b border-[#E8EAF2] sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex justify-between items-center">
        <Link to="/dashboard">
          <BrandMark />
        </Link>

        <div className="flex items-center gap-3">
          {user && (
            <>
              <Link
                to="/profile"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#E8EAF2] text-xs font-medium text-[#20243A] hover:bg-[#F7F8FC] transition"
              >
                <UserCog className="w-3.5 h-3.5 text-[#635BEB]" />
                {user.username}
              </Link>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#E8EAF2] text-xs font-medium text-[#737B91] hover:text-[#C24554] hover:bg-[#FFF1F3] transition cursor-pointer"
              >
                <LogOut className="w-3.5 h-3.5" />
                Logout
              </button>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}
