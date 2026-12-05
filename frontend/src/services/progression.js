const API_URL = import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
async function request(path, token, options = {}) {
  const res = await fetch(`${API_URL}${path}`, { ...options, headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}`, ...(options.headers || {}) } })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || 'Progression request failed')
  return data
}
export const getMyProgression = token => request('/api/progression/me', token)
export const updateMyProfile = (token, payload) => request('/api/progression/me/profile', token, { method: 'PATCH', body: JSON.stringify(payload) })
export const syncMyStats = token => request('/api/progression/sync', token, { method: 'POST' })
export const getPlayerLeaderboard = (token, game) => request(`/api/leaderboards/players${game ? `?game=${encodeURIComponent(game)}` : ''}`, token)
export const getTeamLeaderboard = (token, game) => request(`/api/leaderboards/teams${game ? `?game=${encodeURIComponent(game)}` : ''}`, token)
export const getRewards = token => request('/api/rewards', token)
export const redeemReward = (token, id) => request(`/api/rewards/${id}/redeem`, token, { method: 'POST' })
