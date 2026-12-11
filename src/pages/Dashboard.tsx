import { Link, Navigate } from 'react-router-dom';
import { ArrowRight, ArrowUpRight, BarChart3, FileUser, Video, History, Check, Mic, SlidersHorizontal } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function Dashboard() {
  const { profile, session } = useAuth();
  const name = String(profile?.full_name || session?.user.user_metadata.full_name || 'there').split(' ')[0];
  if (profile?.role === 'recruiter') return <Navigate to="/evaluator" replace />;
  if (profile?.role === 'admin') return <Navigate to="/admin" replace />;
  const hasSkills = Boolean(profile?.skills?.length);
  const hasRole = Boolean(profile?.preferred_role);
  return <div className="overview professional-overview">
    <div className="page-heading"><div><div className="eyebrow small-eyebrow">OVERVIEW</div><h1>Welcome back, {name}.</h1><p>Prepare for your next interview. Keep your progress in one place.</p></div><Link className="button secondary" to="/profile">Edit profile <ArrowUpRight size={15}/></Link></div>
    <div className="overview-workbench">
      <section className="practice-workspace" aria-labelledby="practice-title">
        <div className="workspace-card-top"><span className="workspace-symbol"><Video size={22}/></span><span className="workspace-card-label">INTERVIEW PRACTICE</span><span className="pill">Your workspace</span></div>
        <h2 id="practice-title">Preparation that works<br/>around you.</h2>
        <p>Choose a role, work through a focused interview, and review your answers with actionable feedback.</p>
        <div className="practice-formats"><span>Technical</span><span>Behavioral</span><span>HR</span><span>Aptitude</span></div>
        <div className="workspace-start"><Link className="button" to="/interview">Explore mock interviews <ArrowRight size={16}/></Link><span>5 questions per session</span></div>
        <div className="workspace-details"><span><SlidersHorizontal size={14}/> Choose your difficulty</span><span><Mic size={14}/> Type or record answers</span></div>
      </section>
      <section className="readiness-card" aria-labelledby="readiness-title"><div className="section-line"><h2 id="readiness-title">Before you begin</h2><span className="readiness-count">{Number(hasSkills)+Number(hasRole)}/2</span></div><p>A few details make your practice more relevant.</p><Link to="/profile" className="readiness-item"><span className={hasRole?'readiness-check done':'readiness-check'}>{hasRole?<Check size={14}/>: '1'}</span><div><strong>Set your target role</strong><small>{profile?.preferred_role || 'Tell us what you’re preparing for'}</small></div><ArrowUpRight size={15}/></Link><Link to="/profile" className="readiness-item"><span className={hasSkills?'readiness-check done':'readiness-check'}>{hasSkills?<Check size={14}/>: '2'}</span><div><strong>Add your skills</strong><small>{hasSkills?`${profile?.skills.length} skills on your profile`:'Focus your questions on your strengths'}</small></div><ArrowUpRight size={15}/></Link><div className="readiness-note">A useful starting point: answer one question out loud before your first session.</div></section>
    </div>
    <section aria-labelledby="tools-title"><div className="overview-section-heading"><h2 id="tools-title">Your next steps</h2><span>Preparation tools</span></div><div className="workspace-tools">{[
      {icon:FileUser,title:'Resume & skills',description:'Upload your resume and review extracted skills.',link:'Manage resume',to:'/resume'},
      {icon:BarChart3,title:'Practice progress',description:'Review assessed sessions and areas to improve.',link:'View progress',to:'/analytics'},
      {icon:History,title:'Your practice history',description:'Resume a session or revisit your saved answers.',link:'View interviews',to:'/interviews'},
    ].map(({icon:Icon,title,description,link,to})=><Link className="workspace-tool" to={to} key={to}><div className="tool-heading"><Icon size={20}/><ArrowUpRight size={16}/></div><h3>{title}</h3><p>{description}</p><span>{link}<ArrowRight size={14}/></span></Link>)}</div></section>
  </div>;
}
