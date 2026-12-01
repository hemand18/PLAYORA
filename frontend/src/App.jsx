import { useEffect, useMemo, useState } from 'react'
import { ArrowRight, ArrowUpRight, Bell, ChevronDown, Crosshair, Gamepad2, Menu, ShieldCheck, Swords, Trophy, Users, Zap } from 'lucide-react'
import { games, scrims } from './data/scrims'
import AuthPanel from './components/AuthPanel'
import Dashboard from './components/Dashboard'
import { getMe } from './services/auth'
import TeamsPage from './components/TeamsPage'
import ScrimsPage from './components/ScrimsPage'
import MatchManagementPage from './components/MatchManagementPage'
import TournamentPage from './components/TournamentPage'
import AdminDashboard from './components/AdminDashboard'
import ChatCenter from './components/ChatCenter'
import ProgressionCenter from './components/ProgressionCenter'
import CommunityHub from './components/CommunityHub'
import BillingCenter from './components/BillingCenter'

function Logo() {
  return <a className="brand" href="#"><span className="brand-mark">P</span><span>PLAYORA<span className="brand-dot">.</span></span></a>
}

function Header({ onLogin, user, onLogout }) {
  const [open, setOpen] = useState(false)
  return <header className="header wrap">
    <Logo />
    <button className="mobile-menu" onClick={() => setOpen(!open)} aria-label="Toggle navigation"><Menu /></button>
    <nav className={open ? 'nav nav-open' : 'nav'}>
      <a className="active" href="#scrims">Explore scrims</a>
      <a href="#tournaments">Tournaments</a>
      <a href="#leaderboard">Leaderboard</a>
      <a href="#how">How it works</a>
    </nav>
    <div className="header-actions"><button className="icon-btn" aria-label="Notifications"><Bell size={18}/></button>{user ? <><button className="btn btn-outline" onClick={onLogin}>My dashboard</button><button className="btn btn-primary" onClick={onLogout}>Log out</button></> : <><button className="btn btn-outline" onClick={onLogin}>Log in</button><button className="btn btn-primary" onClick={onLogin}>Join PLAYORA <ArrowUpRight size={16}/></button></>}</div>
  </header>
}

function GameIcon({ game }) {
  const item = games.find(g => g.name === game)
  return <span className={`game-icon ${item?.key || ''}`}>{item?.mark || 'P'}</span>
}

function ScrimCard({ item }) {
  return <article className="scrim-card">
    <div className={`card-art art-${item.accent}`}><span className="art-grid"></span><span className="art-word">{item.game === 'Valorant' ? 'VAL' : item.game === 'BGMI' ? 'BATTLEGROUNDS' : item.game === 'Free Fire' ? 'FREE FIRE' : 'CALL OF DUTY'}</span><span className="art-symbol"><Crosshair size={72}/></span><span className={`status ${item.type.toLowerCase()}`}>{item.type}</span><GameIcon game={item.game}/></div>
    <div className="card-content">
      <div className="eyebrow">{item.game} <span>•</span> {item.mode}</div>
      <h3>{item.title}</h3>
      <div className="card-meta"><span>{item.map}</span><span>{item.time}</span></div>
      <div className="slot-line"><span>Slots filled</span><strong>{item.slots}</strong></div>
      <div className="slot-track"><span style={{width: `${parseInt(item.slots) / parseInt(item.slots.split('/')[1]) * 100}%`}} /></div>
      <div className="card-bottom"><div><small>Prize / format</small><strong>{item.prize}</strong></div><div><small>Entry</small><strong>{item.entry}</strong></div><button className="round-arrow" aria-label={`View ${item.title}`}><ArrowUpRight size={18}/></button></div>
    </div>
  </article>
}

function App() {
  const [view, setView] = useState('home')
  const [user, setUser] = useState(null)
  const [selected, setSelected] = useState('all')
  const visible = useMemo(() => selected === 'all' ? scrims : scrims.filter(s => s.key === selected), [selected])
  useEffect(() => {
    const token = localStorage.getItem('playora_token')
    if (token) getMe(token).then(profile => { setUser(profile); setView('dashboard') }).catch(() => localStorage.removeItem('playora_token'))
  }, [])
  function handleAuthenticated(result) {
    // Starter only. Production should use secure HttpOnly cookies + CSRF protection.
    localStorage.setItem('playora_token', result.access_token)
    setUser(result.user); setView('dashboard')
  }
  function logout() { localStorage.removeItem('playora_token'); setUser(null); setView('home') }
  if (view === 'auth') return <AuthPanel onBack={() => setView('home')} onAuthenticated={handleAuthenticated}/>
  if (view === 'dashboard' && user) return <Dashboard user={user} onLogout={logout} onHome={() => setView('home')} onTeams={() => setView('teams')} onScrims={() => setView('scrims')} onMatches={() => setView('matches')} onTournaments={() => setView('tournaments')} onChat={() => setView('chat')} onProgress={() => setView('progress')} onCommunity={() => setView('community')} onBilling={() => setView('billing')} onAdmin={() => setView('admin')}/>
  if (view === 'teams' && user) return <TeamsPage user={user} onBack={() => setView('dashboard')}/>
  if (view === 'scrims' && user) return <ScrimsPage user={user} onBack={() => setView('dashboard')}/>
  if (view === 'matches' && user) return <MatchManagementPage user={user} onBack={() => setView('dashboard')}/>
  if (view === 'tournaments' && user) return <TournamentPage user={user} onBack={() => setView('dashboard')}/>
  if (view === 'chat' && user) return <ChatCenter user={user} onBack={() => setView('dashboard')}/>
  if (view === 'progress' && user) return <ProgressionCenter user={user} onBack={() => setView('dashboard')}/>
  if (view === 'community' && user) return <CommunityHub user={user} onBack={() => setView('dashboard')}/>
  if (view === 'billing' && user) return <BillingCenter user={user} onBack={() => setView('dashboard')}/>
  if (view === 'admin' && user?.role === 'admin') return <AdminDashboard user={user} onBack={() => setView('dashboard')}/>
  if (view === 'admin' && user) return <Dashboard user={user} onLogout={logout} onHome={() => setView('home')} onTeams={() => setView('teams')} onScrims={() => setView('scrims')} onMatches={() => setView('matches')} onTournaments={() => setView('tournaments')} onChat={() => setView('chat')} onProgress={() => setView('progress')} onCommunity={() => setView('community')} onBilling={() => setView('billing')}/>
  return <div className="app-shell">
    <div className="topline"><span><span className="live-dot"/> THE NEXT MATCH IS YOURS</span><span>YOUR GAME. YOUR PEOPLE. YOUR PLAYORA. <ArrowUpRight size={12}/></span></div>
    <Header onLogin={() => setView(user ? 'dashboard' : 'auth')} user={user} onLogout={logout}/>
    <main>
      <section className="hero wrap">
        <div className="hero-copy">
          <div className="kicker"><span className="kicker-line"/> THE ARENA IS OPEN</div>
          <h1>FIND YOUR<br/><em>LOBBY.</em><br/>OWN THE <span className="outline-text">MOMENT.</span></h1>
          <p className="hero-desc">The competitive hub built for players who show up. Discover scrims, bring your squad, and turn every match into a statement.</p>
          <div className="hero-actions"><a className="btn btn-primary btn-large" href="#scrims">Explore scrims <ArrowRight size={18}/></a><a className="text-link" href="#how">How PLAYORA works <ArrowUpRight size={16}/></a></div>
          <div className="hero-proof"><div className="avatar-stack"><i>R</i><i>K</i><i>A</i><i>+</i></div><span><strong>Built for the grind.</strong><br/>Made for every kind of competitor.</span></div>
        </div>
        <div className="hero-visual">
          <div className="visual-orbit orbit-one"></div><div className="visual-orbit orbit-two"></div>
          <div className="visual-cross">✳</div>
          <div className="visual-panel"><div className="panel-top"><span>PLAYORA / ARENA 001</span><span className="live-pill"><i/> LIVE ECOSYSTEM</span></div><div className="panel-art"><div className="panel-scan"></div><div className="panel-emblem"><Swords size={92} strokeWidth={1.1}/></div><div className="panel-caption"><span>ENTER THE</span><strong>COMPETITIVE<br/>CIRCUIT</strong></div></div><div className="panel-bottom"><span>EST. FOR THE FEARLESS</span><span>IND / 2026</span></div></div>
          <div className="floating-tag tag-top"><Zap size={15}/> MATCHMAKING, REIMAGINED</div><div className="floating-tag tag-bottom"><Trophy size={16}/> EVERY MATCH COUNTS</div>
        </div>
      </section>

      <section className="stats-strip wrap">
        <div><strong>04</strong><span>GAMES TO PLAY</span></div><div><strong>24<span className="plus">/7</span></strong><span>THE GRIND NEVER STOPS</span></div><div><strong>01</strong><span>PLACE FOR YOUR SQUAD</span></div><div className="stats-cta"><span>READY TO QUEUE UP?</span><a href="#scrims">Find your next scrim <ArrowUpRight size={15}/></a></div>
      </section>

      <section className="section wrap" id="scrims">
        <div className="section-heading"><div><div className="kicker"><span className="kicker-line"/> PICK YOUR BATTLE</div><h2>SCRIMS <em>IN PLAY.</em></h2><p>Find the right lobby. Lock in your squad. Make it count.</p></div><a className="text-link" href="#scrims">View all scrims <ArrowUpRight size={16}/></a></div>
        <div className="filter-row">{games.map(g => <button key={g.key} className={selected === g.key ? 'filter active-filter' : 'filter'} onClick={() => setSelected(g.key)}>{g.key !== 'all' && <GameIcon game={g.name}/ >}{g.name}</button>)}</div>
        <div className="scrim-grid">{visible.map(item => <ScrimCard item={item} key={item.id}/>)}</div>
        <div className="center-action"><button className="btn btn-outline">Explore all lobbies <ArrowRight size={16}/></button></div>
      </section>

      <section className="manifesto" id="how"><div className="wrap manifesto-inner"><div><div className="kicker"><span className="kicker-line"/> MORE THAN A MATCH</div><h2>BUILT FOR THE<br/><em>ONES WHO PLAY.</em></h2></div><div className="manifesto-copy"><p>Casual warm-ups or high-stakes showdowns — PLAYORA gives your team a place to compete, connect, and level up.</p><div className="benefits"><div><Users/><strong>Find your people</strong><span>Bring your team together.</span></div><div><ShieldCheck/><strong>Play with purpose</strong><span>Clear rules. Better lobbies.</span></div><div><Trophy/><strong>Earn your place</strong><span>Build a record that matters.</span></div></div></div></div></section>

      <section className="section wrap" id="tournaments"><div className="tournament-banner"><div><div className="kicker"><span className="kicker-line"/> THE NEXT LEVEL</div><h2>YOUR SQUAD.<br/><em>YOUR STORY.</em></h2><p>Tournaments, team rivalries, and a community that knows the game.</p><button className="btn btn-primary">Discover tournaments <ArrowRight size={17}/></button></div><div className="trophy-art"><div className="trophy-ring"></div><Trophy size={150} strokeWidth={0.8}/><span>RISE<br/>ABOVE</span></div></div></section>
    </main>
    <footer className="footer"><div className="wrap footer-inner"><div><Logo/><p>Find your lobby. Own the moment.</p></div><div className="footer-links"><a href="#scrims">Scrims</a><a href="#tournaments">Tournaments</a><a href="#leaderboard">Leaderboard</a><a href="#how">About PLAYORA</a></div><span className="copyright">© 2026 PLAYORA. BUILT TO COMPETE.</span></div></footer>
  </div>
}

export default App
