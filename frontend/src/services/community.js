const API_URL = import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
async function request(path, token, options = {}) {
  const res = await fetch(`${API_URL}${path}`, { ...options, headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}`, ...(options.headers || {}) } })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || 'Community request failed')
  return data
}
const post = (path, token, body = {}) => request(path, token, { method: 'POST', body: JSON.stringify(body) })
export const searchCommunity = (token, q, kind='all') => request(`/api/community/search?q=${encodeURIComponent(q)}&kind=${kind}`, token)
export const getMatchmaking = (token, game, region) => request(`/api/community/matchmaking?game=${encodeURIComponent(game)}${region ? `&region=${encodeURIComponent(region)}` : ''}`, token)
export const getFriends = token => request('/api/community/friends', token)
export const sendFriendRequest = (token,id) => post(`/api/community/friends/${id}`,token)
export const respondFriend = (token,id,action) => request(`/api/community/friends/${id}`,token,{method:'PATCH',body:JSON.stringify({action})})
export const toggleFollow = (token,id) => post(`/api/community/follow/${id}`,token)
export const getRecruitments = (token,game) => request(`/api/community/recruitments${game ? `?game=${encodeURIComponent(game)}` : ''}`,token)
export const createRecruitment = (token,payload) => post('/api/community/recruitments',token,payload)
export const applyRecruitment = (token,id,message) => post(`/api/community/recruitments/${id}/apply`,token,{message})
export const getFeed = token => request('/api/community/feed',token)
export const createPost = (token,payload) => post('/api/community/feed',token,payload)
export const toggleLike = (token,id) => post(`/api/community/feed/${id}/like`,token)
export const createComment = (token,id,body) => post(`/api/community/feed/${id}/comments`,token,{body})
export const getMyTeams = token => request('/api/teams?mine=true',token)
