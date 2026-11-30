import { ArrowLeft, CalendarDays, Gamepad2, LogOut, Shield, Trophy, Users } from 'lucide-react'
const roleCopy = { player: ['Player dashboard', 'Your matches, registrations and competitive progress.'], team: ['Team workspace', 'Manage your roster and get your squad match-ready.'], organizer: ['Organizer studio', 'Your home base for hosting and managing scrims.'], admin: ['Admin control room', 'Platform oversight and community operations.'] }
export default function Dashboard({ user, onLogout, onHome }) {
  const config = roleCopy[user.role] || roleCopy.player
  return <main className="dashboard-page wrap">
    <div className="dashboard-top"><button className="back-link" onClick={onHome}><ArrowLeft size={16}/> PLAYORA home</button><button className="btn btn-outline" onClick={onLogout}><LogOut size={15}/> Log out</button></div>
    <section className="welcome-panel"><div><div className="kicker"><span className="kicker-line"/> PLAYER NETWORK / {user.role.toUpperCase()}</div><h1>WELCOME IN,<br/><em>{user.full_name.split(' ')[0].toUpperCase()}.</em></h1><p>{config[1]}</p></div><div className="welcome-emblem"><Shield size={90}/></div></section>
    <div className="dashboard-heading"><div><span className="kicker">YOUR PLAYORA SPACE</span><h2>{config[0]}</h2></div><span className="account-chip"><span className="live-dot"/> ACCOUNT ACTIVE</span></div>
    <div className="dashboard-grid">
      <article className="dash-tile"><Gamepad2/><span>DISCOVER</span><h3>Find scrims</h3><p>Explore lobbies across your favourite games.</p><button onClick={onHome}>Explore lobbies →</button></article>
      <article className="dash-tile"><CalendarDays/><span>YOUR SCHEDULE</span><h3>Match calendar</h3><p>Your registered matches will appear here.</p><small>COMING IN THE NEXT BUILD</small></article>
      <article className="dash-tile"><Users/><span>YOUR COMMUNITY</span><h3>Teams & roster</h3><p>Build your squad and manage player invites.</p><small>COMING IN THE NEXT BUILD</small></article>
      <article className="dash-tile"><Trophy/><span>YOUR PROGRESS</span><h3>Stats & rankings</h3><p>Track results and climb the leaderboard.</p><small>COMING IN THE NEXT BUILD</small></article>
    </div>
    <div className="profile-summary"><div><div className="profile-avatar">{user.full_name.slice(0,1).toUpperCase()}</div><div><strong>{user.full_name}</strong><p>{user.email}</p></div></div><span className="role-badge">{user.role}</span></div>
  </main>
}
