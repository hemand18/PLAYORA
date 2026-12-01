import { ArrowLeft, CalendarDays, Gamepad2, LogOut, MessageCircle, Shield, ShieldCheck, Trophy, Users, Radio, Search, Crown, Wallet } from 'lucide-react'
const roleCopy = { player: ['Player dashboard', 'Your matches, registrations and competitive progress.'], team: ['Team workspace', 'Manage your roster and get your squad match-ready.'], organizer: ['Organizer studio', 'Your home base for hosting and managing scrims.'], admin: ['Admin control room', 'Platform oversight and community operations.'] }
export default function Dashboard({ user, onLogout, onHome, onTeams, onScrims, onMatches, onTournaments, onChat, onProgress, onCommunity, onBilling, onAdmin }) {
  const config = roleCopy[user.role] || roleCopy.player
  return <main className="dashboard-page wrap">
    <div className="dashboard-top"><button className="back-link" onClick={onHome}><ArrowLeft size={16}/> PLAYORA home</button><button className="btn btn-outline" onClick={onLogout}><LogOut size={15}/> Log out</button></div>
    <section className="welcome-panel"><div><div className="kicker"><span className="kicker-line"/> PLAYER NETWORK / {user.role.toUpperCase()}</div><h1>WELCOME IN,<br/><em>{user.full_name.split(' ')[0].toUpperCase()}.</em></h1><p>{config[1]}</p></div><div className="welcome-emblem"><Shield size={90}/></div></section>
    <div className="dashboard-heading"><div><span className="kicker">YOUR PLAYORA SPACE</span><h2>{config[0]}</h2></div><span className="account-chip"><span className="live-dot"/> ACCOUNT ACTIVE</span></div>
    <div className="dashboard-grid">
      <article className="dash-tile"><Gamepad2/><span>DISCOVER</span><h3>Find scrims</h3><p>Explore lobbies across your favourite games.</p><button onClick={onScrims}>Explore lobbies →</button></article>
      <article className="dash-tile"><CalendarDays/><span>YOUR SCHEDULE</span><h3>Match calendar</h3><p>Your registered matches will appear here.</p><button onClick={onScrims}>View registrations →</button></article>
      <article className="dash-tile"><Users/><span>YOUR COMMUNITY</span><h3>Teams & roster</h3><p>Build your squad and manage player invites.</p><button onClick={onTeams}>Open team management →</button></article>
      <article className="dash-tile"><CalendarDays/><span>MATCH OPERATIONS</span><h3>Match center</h3><p>Open secure lobbies, follow match updates and view results.</p><button onClick={onMatches}>Open match center →</button></article>
      <article className="dash-tile"><MessageCircle/><span>YOUR NETWORK</span><h3>Comms center</h3><p>Player DMs, team channels, match chat and live updates.</p><button onClick={onChat}>Open communications →</button></article>
      <article className="dash-tile"><Radio/><span>YOUR COMMUNITY</span><h3>Player network</h3><p>Find teammates, match with similar players, recruit and share updates.</p><button onClick={onCommunity}>Open community hub →</button></article>
      <article className="dash-tile"><Trophy/><span>YOUR PROGRESS</span><h3>Stats & rankings</h3><p>Player profile, verified stats, team rankings, XP, achievements and rewards.</p><button onClick={onProgress}>Open player progression →</button></article>
      <article className="dash-tile"><Crown/><span>PREMIUM & REWARDS</span><h3>Membership & wallet</h3><p>Upgrade your membership, manage wallet funds, redeem referral rewards and view billing history.</p><button onClick={onBilling}>Open membership & wallet →</button></article>
      <article className="dash-tile"><Trophy/><span>TOURNAMENT OPS</span><h3>Championships</h3><p>Follow brackets, scheduled rounds and prize status.</p>{user.role === 'admin' && <button onClick={onAdmin}><ShieldCheck size={17}/> Admin Control Room</button>}<button onClick={onTournaments}>Open tournaments →</button></article>
    </div>
    <div className="profile-summary"><div><div className="profile-avatar">{user.full_name.slice(0,1).toUpperCase()}</div><div><strong>{user.full_name}</strong><p>{user.email}</p></div></div><span className="role-badge">{user.role}</span></div>
  </main>
}
