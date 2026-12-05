const API_URL = import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

async function request(path, token, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      ...(options.headers || {}),
    },
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || 'Request failed')
  return data
}

export const getTeams = (token, game = '') =>
  request(`/api/teams${game ? `?game=${encodeURIComponent(game)}` : ''}`, token)
export const getMyTeams = token => request('/api/teams?mine=true', token)
export const getTeam = (token, id) => request(`/api/teams/${id}`, token)
export const createTeam = (token, payload) =>
  request('/api/teams', token, { method: 'POST', body: JSON.stringify(payload) })
export const invitePlayer = (token, teamId, email) =>
  request(`/api/teams/${teamId}/invites`, token, { method: 'POST', body: JSON.stringify({ email }) })
export const getMyInvites = token => request('/api/team-invites/me', token)
export const respondToInvite = (token, inviteId, action) =>
  request(`/api/team-invites/${inviteId}/respond`, token, { method: 'POST', body: JSON.stringify({ action }) })
export const removeTeamMember = (token, teamId, userId) =>
  request(`/api/teams/${teamId}/members/${userId}`, token, { method: 'DELETE' })
