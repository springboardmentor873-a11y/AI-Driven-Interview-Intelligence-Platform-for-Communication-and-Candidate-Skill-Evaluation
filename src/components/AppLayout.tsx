import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { BarChart3, Bell, ChevronRight, FileBarChart, FileUser, LayoutDashboard, LogOut, Menu, Settings, UserRound, Video, X, History } from 'lucide-react';
import { Brand, Notice } from './ui';
import { useAuth } from '../context/AuthContext';
import { readableError } from '../lib/validation';
import { supabase } from '../lib/supabase';

const navigation = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Overview' }, { to: '/interview', icon: Video, label: 'Start interview', soon: false },
  { to: '/interviews', icon: History, label: 'My interviews' }, { to: '/resume', icon: FileUser, label: 'My resume' },
  { to: '/analytics', icon: BarChart3, label: 'Progress' }, { to: '/reports', icon: FileBarChart, label: 'Reports' },
];
export default function AppLayout() {
  const { profile, session, signOut, profileError, reloadProfile } = useAuth(); const location = useLocation(); const navigate = useNavigate();
  const [open, setOpen] = useState(false); const [notifications, setNotifications] = useState(false); const [error, setError] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { setOpen(false); setNotifications(false); }, [location.pathname]);
  useEffect(() => { const listener = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); setNotifications(false); } }; window.addEventListener('keydown', listener); return () => window.removeEventListener('keydown', listener); }, []);
  const [unread,setUnread] = useState(0);
  useEffect(() => {
    let active=true;
    async function refresh() {
      if (!supabase || !session) return;
      const {count,error}=await supabase.from('notifications').select('id',{count:'exact',head:true}).eq('user_id',session.user.id).is('read_at',null).lte('due_at',new Date().toISOString());
      if(active&&!error)setUnread(count||0);
    }
    void refresh();const timer=setInterval(()=>{if(!document.hidden)void refresh();},30000);
    return()=>{active=false;clearInterval(timer);};
  },[session?.user.id,location.pathname]);
  const fullName = profile?.full_name || session?.user.user_metadata.full_name || 'Candidate';
  const initials = fullName.split(' ').filter(Boolean).slice(0, 2).map((s: string) => s[0]).join('').toUpperCase();
  async function logout() { setBusy(true); try { await signOut(); navigate('/login'); } catch (error) { setError(readableError(error)); } finally { setBusy(false); } }
  const links = profile?.role === 'admin' ? [{to:'/admin',icon:LayoutDashboard,label:'Administration',soon:false},{to:'/evaluator',icon:UserRound,label:'Review sessions',soon:false},{to:'/reports',icon:FileBarChart,label:'Reports',soon:false}] : profile?.role === 'recruiter' ? [{to:'/evaluator',icon:LayoutDashboard,label:'Evaluator workspace',soon:false},{to:'/reports',icon:FileBarChart,label:'Assigned reports',soon:false}] : navigation;
  const title = [...links, { to: '/profile', label: 'My profile' }, { to: '/settings', label: 'Settings' }].find(item => item.to === location.pathname)?.label || 'Your workspace';
  return <div className="app-layout"><a className="skip-link" href="#main-content">Skip to content</a>{open && <button className="sidebar-overlay" aria-label="Close navigation" onClick={() => setOpen(false)} />}<aside className={`sidebar ${open ? 'sidebar-open' : ''}`}><div className="sidebar-brand"><Brand compact /><button className="icon-button mobile-only" aria-label="Close navigation" onClick={() => setOpen(false)}><X /></button></div><div className="workspace-label">{profile?.role === 'recruiter' ? 'EVALUATOR WORKSPACE' : profile?.role === 'admin' ? 'ADMIN WORKSPACE' : 'CANDIDATE WORKSPACE'}</div><nav aria-label="Main navigation">{links.map(({ to, icon: Icon, label, soon }) => <NavLink key={to} to={to} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}><Icon size={19} /><span>{label}</span>{soon && <span className="nav-dot" />}</NavLink>)}</nav><nav className="sidebar-bottom" aria-label="Account navigation"><NavLink className="nav-link" to="/profile"><UserRound size={19} />Profile</NavLink><NavLink className="nav-link" to="/settings"><Settings size={19} />Settings</NavLink><button className="nav-link logout-button" onClick={logout} disabled={busy}><LogOut size={19} />{busy ? 'Signing out…' : 'Sign out'}</button></nav><div className="sidebar-user"><div className="avatar small">{initials}</div><div><strong>{fullName}</strong><span>{profile?.role === 'recruiter' ? 'Evaluator account' : profile?.role === 'admin' ? 'Admin account' : 'Candidate account'}</span></div></div></aside><div className="app-content"><header className="app-header"><div className="breadcrumb"><button className="icon-button mobile-only" onClick={() => setOpen(true)} aria-label="Open navigation" aria-expanded={open}><Menu /></button><span>Workspace</span><ChevronRight size={14} /><strong>{title}</strong></div><div className="header-actions"><span className="header-date">{new Date().toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}</span><div className="notification-wrap"><button className="icon-button notification-button" aria-label={unread?`Notifications, ${unread} unread`:"Notifications"} aria-expanded={notifications} onClick={() => setNotifications(!notifications)}><Bell size={20} />{unread>0&&<span className="notification-count">{unread>99?'99+':unread}</span>}</button>{notifications && <div className="notification-popover" role="status"><Bell size={22} /><strong>Notifications</strong><p>View session updates and scheduled practice reminders.</p><NavLink className="subtle-link" to="/notifications">Open notifications</NavLink></div>}</div><NavLink to="/profile" className="avatar small" aria-label="Open your profile">{initials}</NavLink></div></header><main id="main-content" className="main-content"><Notice>{error}</Notice>{profileError && <Notice>We couldn’t load your profile. {profileError} <button className="text-button" onClick={() => void reloadProfile()}>Try again</button></Notice>}<div className="workspace-page" key={location.pathname}><Outlet /></div></main><footer className="app-footer"><span>Interview preparation workspace</span><span>SmartHire AI</span></footer></div></div>;
}
