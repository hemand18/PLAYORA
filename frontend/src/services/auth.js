const API_URL = import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
  })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || 'Something went wrong. Please try again.')
  return data
}
export const registerUser = payload => request('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) })
export const loginUser = payload => request('/api/auth/login', { method: 'POST', body: JSON.stringify(payload) })
export const getMe = token => request('/api/auth/me', { headers: { Authorization: `Bearer ${token}` } })
