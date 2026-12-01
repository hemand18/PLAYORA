import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowLeft, Bell, Hash, MessageCircle, Send, ShieldCheck, Users, Wifi, WifiOff } from 'lucide-react'
import { connectPlayoraSocket, createDirectChat, createMatchChat, createTeamChat, getChatMessages, getChatRooms, markChatRead, searchChatPlayers } from '../services/chat'

export default function ChatCenter({ user, onBack }) {
  const token = localStorage.getItem('playora_token')
  const [rooms, setRooms] = useState([])
  const [active, setActive] = useState(null)
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [typing, setTyping] = useState('')
  const [online, setOnline] = useState(false)
  const [socketRetry, setSocketRetry] = useState(0)
  const [activity, setActivity] = useState([])
  const [error, setError] = useState('')
  const [ids, setIds] = useState({ player: '', team: '', match: '' })
  const [playerResults, setPlayerResults] = useState([])
  const socketRef = useRef(null)
  const typingTimer = useRef(null)
  const retryTimer = useRef(null)
  const heartbeatTimer = useRef(null)
  const loadRooms = useCallback(async () => { try { setRooms(await getChatRooms(token)) } catch (e) { setError(e.message) } }, [token])
  useEffect(() => { loadRooms() }, [loadRooms])
  useEffect(() => {
    const query = ids.player.trim()
    if (query.length < 2) { setPlayerResults([]); return }
    const timer = setTimeout(() => searchChatPlayers(token, query).then(setPlayerResults).catch(() => setPlayerResults([])), 250)
    return () => clearTimeout(timer)
  }, [ids.player, token])
  useEffect(() => {
    let socket
    let cancelled = false
    try { socket = connectPlayoraSocket(token, active?.id, event => {
      if (event.type === 'connected') setOnline(true)
      if (event.type === 'message' && event.message?.room_id === active?.id) setMessages(prev => prev.some(m => m.id === event.message.id) ? prev : [...prev, event.message])
      if (event.type === 'typing' && event.user_id !== user.id) setTyping(event.active ? `${event.name} is typing…` : '')
      if (event.type === 'presence') setActivity(prev => [{ id: Date.now(), text: `Player ${event.user_id} is ${event.status}` }, ...prev].slice(0, 8))
      if (event.type === 'chat_notification') { setActivity(prev => [{ id: Date.now(), text: `${event.sender_name}: ${event.preview}` }, ...prev].slice(0, 8)); loadRooms() }
      if (event.type === 'match_update') setActivity(prev => [{ id: Date.now(), text: `${event.title}: ${event.message}` }, ...prev].slice(0, 8))
      if (event.type === 'error') setError(event.message)
    }) } catch { setOnline(false) }
    socketRef.current = socket
    socket.onopen = () => setOnline(true)
    socket.onclose = event => {
      setOnline(false)
      if (!cancelled && event.code !== 4401 && event.code !== 4403) retryTimer.current = setTimeout(() => setSocketRetry(v => v + 1), 1800)
    }
    socket.onerror = () => setOnline(false)
    heartbeatTimer.current = setInterval(() => { if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: 'ping' })) }, 25000)
    return () => { cancelled = true; clearTimeout(retryTimer.current); clearInterval(heartbeatTimer.current); socket.onclose = null; socket.close(); socketRef.current = null; setOnline(false) }
  }, [token, active?.id, user.id, loadRooms, socketRetry])
  useEffect(() => {
    if (!active) { setMessages([]); return }
    getChatMessages(token, active.id).then(setMessages).catch(e => setError(e.message))
    markChatRead(token, active.id).catch(() => {})
  }, [active?.id, token])
  async function openDirect(userId) { try { const room = await createDirectChat(token, userId); await loadRooms(); setActive(room); setPlayerResults([]); setIds(v => ({ ...v, player: '' })) } catch (e) { setError(e.message) } }
  async function create(kind) {
    setError('')
    try {
      const value = Number(ids[kind]); if (!Number.isInteger(value) || value < 1) throw new Error('Enter a valid numeric ID')
      if (kind === 'player') { await openDirect(value); return }
      const room = kind === 'team' ? await createTeamChat(token, value) : await createMatchChat(token, value)
      await loadRooms(); setActive(room)
    } catch (e) { setError(e.message) }
  }
  function send() {
    const body = draft.trim(); if (!body || !active || !socketRef.current || socketRef.current.readyState !== WebSocket.OPEN) return
    socketRef.current.send(JSON.stringify({ type: 'message', body })); setDraft('')
  }
  function onTyping(value) {
    setDraft(value)
    if (socketRef.current?.readyState === WebSocket.OPEN) socketRef.current.send(JSON.stringify({ type: 'typing', active: true }))
    clearTimeout(typingTimer.current)
    typingTimer.current = setTimeout(() => socketRef.current?.readyState === WebSocket.OPEN && socketRef.current.send(JSON.stringify({ type: 'typing', active: false })), 900)
  }
  return <main className="chat-page wrap">
    <div className="dashboard-top"><button className="back-link" onClick={onBack}><ArrowLeft size={16}/> Dashboard</button><span className={`chat-connection ${online ? 'is-online' : ''}`}>{online ? <Wifi size={15}/> : <WifiOff size={15}/>} {online ? 'REAL-TIME CONNECTED' : 'RECONNECTING'}</span></div>
    <div className="chat-heading"><div><span className="kicker">PLAYORA NETWORK / STEP 08</span><h1>COMMS <em>CENTER.</em></h1><p>Coordinate with your squad, message players and follow live match activity.</p></div><div className="chat-secure"><ShieldCheck/><span>Private rooms<br/>Authenticated access</span></div></div>
    {error && <div className="chat-error">{error}<button onClick={() => setError('')}>Dismiss</button></div>}
    <section className="chat-layout">
      <aside className="chat-sidebar">
        <div className="chat-side-title"><strong>CONVERSATIONS</strong><span>{rooms.length}</span></div>
        <div className="chat-create"><label>Start a conversation</label>
          <div className="chat-create-row"><input placeholder="Find player by name or ID" value={ids.player} onChange={e => setIds(v => ({ ...v, player: e.target.value }))}/><button onClick={() => create('player')} title="Start direct chat"><MessageCircle size={16}/></button></div>{playerResults.length > 0 && <div className="chat-player-results">{playerResults.map(player => <button key={player.id} onClick={() => openDirect(player.id)}><span>{player.full_name}</span><small>#{player.id}</small></button>)}</div>}
          <div className="chat-create-row"><input placeholder="Team ID" value={ids.team} onChange={e => setIds(v => ({ ...v, team: e.target.value }))}/><button onClick={() => create('team')} title="Open team chat"><Users size={16}/></button></div>
          <div className="chat-create-row"><input placeholder="Match ID" value={ids.match} onChange={e => setIds(v => ({ ...v, match: e.target.value }))}/><button onClick={() => create('match')} title="Open match chat"><Hash size={16}/></button></div>
        </div>
        <div className="chat-room-list">{rooms.map(room => <button key={room.id} className={`chat-room-item ${active?.id === room.id ? 'selected' : ''}`} onClick={() => setActive(room)}><span className="chat-room-icon">{room.room_type === 'team' ? <Users size={17}/> : room.room_type === 'match' ? <Hash size={17}/> : <MessageCircle size={17}/>}</span><span className="chat-room-copy"><strong>{room.title}</strong><small>{room.last_message || 'Start the conversation'}</small></span>{room.unread_count > 0 && <i>{room.unread_count}</i>}</button>)}</div>
      </aside>
      <section className="chat-main">
        {active ? <><div className="chat-room-header"><div><span className="chat-room-icon"><MessageCircle size={18}/></span><div><strong>{active.title}</strong><small>{active.room_type.toUpperCase()} CHANNEL · MEMBERS ONLY</small></div></div><span className="chat-lock"><ShieldCheck size={15}/> Private</span></div>
          <div className="chat-messages">{messages.length === 0 && <div className="chat-empty"><MessageCircle size={34}/><strong>Start the conversation</strong><span>Keep messages respectful and match-focused.</span></div>}{messages.map(msg => <div key={msg.id} className={`chat-message ${msg.sender_id === user.id || msg.is_mine ? 'mine' : ''}`}><span className="chat-message-avatar">{(msg.sender_name || user.full_name).slice(0,1).toUpperCase()}</span><div><div className="chat-message-meta"><strong>{msg.sender_name || (msg.is_mine ? 'You' : 'Player')}</strong><time>{new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</time></div><p>{msg.body}</p></div></div>)}</div>
          <div className="chat-typing">{typing}</div><div className="chat-compose"><input value={draft} onChange={e => onTyping(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()} maxLength={2000} placeholder="Write a message…"/><button onClick={send} disabled={!draft.trim()}><Send size={17}/> Send</button></div>
        </> : <div className="chat-empty chat-welcome"><MessageCircle size={48}/><h3>YOUR SQUAD IS ONE MESSAGE AWAY.</h3><p>Choose a conversation or create a player, team or match channel using its ID.</p></div>}
      </section>
      <aside className="chat-activity"><div className="chat-side-title"><strong><Bell size={14}/> LIVE ACTIVITY</strong></div><p>Match updates and incoming chat alerts appear here while connected.</p>{activity.length ? activity.map(item => <div className="chat-activity-item" key={item.id}>{item.text}</div>) : <div className="chat-activity-empty">No new activity yet.</div>}<div className="chat-security-note"><ShieldCheck size={17}/><span>Never share passwords, payment details or lobby credentials in public channels.</span></div></aside>
    </section>
  </main>
}
