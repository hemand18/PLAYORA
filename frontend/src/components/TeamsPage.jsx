import { useCallback, useEffect, useState } from 'react'
import { ArrowLeft, ArrowUpRight, Check, ChevronRight, Gamepad2, MailPlus, Plus, Shield, Swords, Trash2, Users, X } from 'lucide-react'
import {
  createTeam, getMyInvites, getMyTeams, getTeam, invitePlayer,
  removeTeamMember, respondToInvite,
} from '../services/teams'

const GAMES = ['BGMI', 'Free Fire', 'Valorant', 'Call of Duty Mobile']
const emptyForm = { name: '', tag: '', game: 'BGMI', description: '', region: 'India' }

export default function TeamsPage({ user, onBack }) {
  const token = localStorage.getItem('playora_token')
  const [teams, setTeams] = useState([])
  const [invites, setInvites] = useState([])
  const [selected, setSelected] = useState(null)
  const [form, setForm] = useState(emptyForm)
  const [inviteEmail, setInviteEmail] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const [myTeams, myInvites] = await Promise.all([getMyTeams(token), getMyInvites(token)])
      setTeams(myTeams)
      setInvites(myInvites)
      if (selected) {
        const stillThere = myTeams.find(t => t.id === selected.id)
        if (stillThere) setSelected(await getTeam(token, selected.id))
        else setSelected(null)
      }
    } catch (err) { setError(err.message) }
    finally { setLoading(false) }
  }, [token, selected?.id])

  useEffect(() => { refresh() }, []) // initial load; actions call refresh explicitly

  async function handleCreate(event) {
    event.preventDefault(); setError(''); setNotice(''); setBusy(true)
    try {
      const team = await createTeam(token, form)
      setNotice(`${team.name} has been created. You are the captain.`)
      setForm(emptyForm); setShowCreate(false)
      const [myTeams] = await Promise.all([getMyTeams(token), getMyInvites(token)])
      setTeams(myTeams)
      setSelected(await getTeam(token, team.id))
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }

  async function openTeam(team) {
    setError(''); setNotice('')
    try { setSelected(await getTeam(token, team.id)) }
    catch (err) { setError(err.message) }
  }

  async function sendInvite(event) {
    event.preventDefault(); if (!selected) return
    setError(''); setNotice(''); setBusy(true)
    try {
      await invitePlayer(token, selected.id, inviteEmail)
      setNotice(`Invitation sent to ${inviteEmail}`)
      setInviteEmail('')
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }

  async function answerInvite(invite, action) {
    setError(''); setNotice('')
    try {
      const result = await respondToInvite(token, invite.id, action)
      setNotice(result.message)
      await refresh()
    } catch (err) { setError(err.message) }
  }

  async function removeMember(member) {
    if (!selected || !window.confirm(`Remove ${member.full_name} from ${selected.name}?`)) return
    setError(''); setNotice('')
    try {
      await removeTeamMember(token, selected.id, member.user_id)
      setNotice(`${member.full_name} was removed from the roster.`)
      setSelected(await getTeam(token, selected.id))
      const updated = await getMyTeams(token); setTeams(updated)
    } catch (err) { setError(err.message) }
  }

  const isCaptain = selected?.captain_id === user.id

  return <main className="teams-page wrap">
    <div className="teams-topbar">
      <button className="back-link" onClick={onBack}><ArrowLeft size={16}/> Back to dashboard</button>
      <div className="teams-brand"><span className="brand-mark">P</span> PLAYORA <span className="brand-dot">/ TEAMS</span></div>
    </div>

    <section className="teams-hero">
      <div><div className="kicker"><span className="kicker-line"/> YOUR SQUAD. YOUR RULES.</div>
        <h1>BUILD YOUR<br/><em>LINEUP.</em></h1>
        <p>Create a team, invite your players and get ready for the next lobby.</p>
      </div>
      <div className="teams-hero-icon"><Users size={104} strokeWidth={0.8}/><span>TEAM NETWORK / 001</span></div>
    </section>

    {notice && <div className="team-notice"><Check size={16}/>{notice}<button onClick={() => setNotice('')}><X size={14}/></button></div>}
    {error && <div className="team-error">{error}<button onClick={() => setError('')}><X size={14}/></button></div>}

    {invites.length > 0 && <section className="invite-section">
      <div className="team-section-heading"><div><div className="kicker"><span className="kicker-line"/> INCOMING REQUESTS</div><h2>TEAM <em>INVITES.</em></h2></div><span className="count-pill">{invites.length} PENDING</span></div>
      <div className="incoming-list">{invites.map(invite => <article className="incoming-card" key={invite.id}>
        <div className="incoming-game"><Gamepad2/></div><div className="incoming-info"><strong>{invite.team_name}</strong><span>{invite.game} · Invited by {invite.inviter_name}</span></div>
        <button className="invite-accept" onClick={() => answerInvite(invite, 'accept')}><Check size={15}/> Accept</button>
        <button className="invite-decline" onClick={() => answerInvite(invite, 'decline')} aria-label="Decline invitation"><X size={16}/></button>
      </article>)}</div>
    </section>}

    <section className="my-teams-section">
      <div className="team-section-heading"><div><div className="kicker"><span className="kicker-line"/> THE ROSTER ROOM</div><h2>YOUR <em>TEAMS.</em></h2></div>
        <button className="btn btn-primary" onClick={() => { setShowCreate(!showCreate); setSelected(null) }}><Plus size={16}/> Create team</button>
      </div>

      {showCreate && <form className="team-create-form" onSubmit={handleCreate}>
        <div className="form-title"><div><span className="kicker">NEW TEAM REGISTRATION</span><h3>Set up your squad.</h3></div><button type="button" className="icon-btn" onClick={() => setShowCreate(false)}><X size={18}/></button></div>
        <div className="team-form-grid">
          <label>Team name<input required minLength="3" maxLength="80" value={form.name} onChange={e => setForm({...form, name:e.target.value})} placeholder="e.g. Shadow Reapers"/></label>
          <label>Team tag<input required minLength="2" maxLength="8" pattern="[A-Za-z0-9]+" value={form.tag} onChange={e => setForm({...form, tag:e.target.value.toUpperCase()})} placeholder="e.g. SRX"/></label>
          <label>Primary game<select value={form.game} onChange={e => setForm({...form, game:e.target.value})}>{GAMES.map(g => <option key={g}>{g}</option>)}</select></label>
          <label>Region<input value={form.region} onChange={e => setForm({...form, region:e.target.value})} maxLength="80" required/></label>
          <label className="full-field">Team description<textarea value={form.description} onChange={e => setForm({...form, description:e.target.value})} maxLength="300" placeholder="Tell players what your team is about…"/></label>
        </div>
        <div className="form-footer"><span>You'll automatically become the team captain.</span><button className="btn btn-primary" disabled={busy}>{busy ? 'Creating…' : 'Create team'} <ArrowUpRight size={15}/></button></div>
      </form>}

      {loading ? <div className="teams-empty">Loading your teams…</div> : teams.length === 0 ? <div className="teams-empty"><div className="empty-emblem"><Swords size={35}/></div><h3>No team. No problem.</h3><p>Create your first team and start building your roster.</p><button className="btn btn-outline" onClick={() => setShowCreate(true)}>Create your first team <Plus size={15}/></button></div> :
        <div className="team-layout">
          <div className="team-list">{teams.map(team => <button className={`team-list-card ${selected?.id === team.id ? 'selected-team' : ''}`} key={team.id} onClick={() => openTeam(team)}>
            <span className="team-monogram">{team.tag.slice(0,2)}</span><span className="team-list-text"><strong>{team.name}</strong><small>{team.game} · {team.member_count} members</small></span><ChevronRight size={17}/>
          </button>)}</div>
          {selected ? <section className="team-detail">
            <div className="team-detail-head"><div className="team-monogram large">{selected.tag.slice(0,2)}</div><div><span className="kicker">{selected.game.toUpperCase()} / {selected.region.toUpperCase()}</span><h3>{selected.name} <small>[{selected.tag}]</small></h3><p>{selected.description || 'No team description added yet.'}</p></div></div>
            <div className="team-stats"><div><strong>{selected.members.length}</strong><span>ROSTER</span></div><div><strong>{selected.invite_code}</strong><span>INVITE CODE</span></div><div><strong>{isCaptain ? 'CAPTAIN' : 'MEMBER'}</strong><span>YOUR ROLE</span></div></div>
            {isCaptain && <form className="invite-form" onSubmit={sendInvite}><div><span className="kicker">GROW YOUR ROSTER</span><strong>Invite a player</strong></div><input type="email" required placeholder="Player's registered email" value={inviteEmail} onChange={e => setInviteEmail(e.target.value)}/><button className="btn btn-primary" disabled={busy}><MailPlus size={15}/> Send invite</button></form>}
            <div className="roster-heading"><h4>TEAM ROSTER <span>{selected.members.length}</span></h4><span>CAPTAIN-LED TEAM</span></div>
            <div className="roster-list">{selected.members.map(member => <div className="roster-member" key={member.user_id}><span className="member-avatar">{member.full_name.slice(0,1).toUpperCase()}</span><div className="member-name"><strong>{member.full_name}</strong><small>{member.email}</small></div><span className={`member-role ${member.member_role}`}>{member.member_role}</span>{isCaptain && member.user_id !== user.id && <button className="remove-member" onClick={() => removeMember(member)} title="Remove player"><Trash2 size={15}/></button>}</div>)}</div>
          </section> : <div className="team-detail-placeholder"><Shield size={34}/><p>Select one of your teams to view its roster and manage invitations.</p></div>}
        </div>}
    </section>
    <p className="teams-footnote">PLAYORA TEAM NETWORK · Fair play. Strong teams. Better lobbies.</p>
  </main>
}
