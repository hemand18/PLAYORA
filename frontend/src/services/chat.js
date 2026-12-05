const API_URL = import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
async function request(path, token, options = {}) {
  const response = await fetch(`${API_URL}${path}`, { ...options, headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}`, ...(options.headers || {}) } })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || 'Chat request failed')
  return data
}
export const searchChatPlayers = (token, query) => request(`/api/chat/players?query=${encodeURIComponent(query)}`, token)
export const getChatRooms = token => request('/api/chat/rooms', token)
export const getChatMessages = (token, roomId) => request(`/api/chat/rooms/${roomId}/messages`, token)
export const markChatRead = (token, roomId) => request(`/api/chat/rooms/${roomId}/read`, token, { method: 'POST' })
export const createDirectChat = (token, userId) => request(`/api/chat/direct/${userId}`, token, { method: 'POST' })
export const createTeamChat = (token, teamId) => request(`/api/chat/team/${teamId}`, token, { method: 'POST' })
export const createMatchChat = (token, matchId) => request(`/api/chat/match/${matchId}`, token, { method: 'POST' })
export function connectPlayoraSocket(token, roomId, onEvent) {
  const base = import.meta.env.VITE_WS_URL || (API_URL.startsWith('https:') ? API_URL.replace(/^https:/, 'wss:') : API_URL.replace(/^http:/, 'ws:'))
  const url = new URL(`${base}/ws`)
  url.searchParams.set('token', token)
  if (roomId) url.searchParams.set('room_id', roomId)
  const socket = new WebSocket(url)
  socket.onmessage = event => { try { onEvent(JSON.parse(event.data)) } catch { /* ignore malformed frames */ } }
  return socket
}
