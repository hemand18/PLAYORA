const API = import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
async function request(path, token, options={}) {
  const response=await fetch(`${API}${path}`,{...options,headers:{'Content-Type':'application/json',...(token?{Authorization:`Bearer ${token}`}:{ }),...(options.headers||{})}})
  const data=await response.json().catch(()=>({}))
  if(!response.ok) throw new Error(data.detail||'Request failed')
  return data
}
export const listScrims=(game='')=>request(`/api/scrims${game?`?game=${encodeURIComponent(game)}`:''}`)
export const createScrim=(token,payload)=>request('/api/scrims',token,{method:'POST',body:JSON.stringify(payload)})
export const publishScrim=(token,id)=>request(`/api/scrims/${id}/publish`,token,{method:'PATCH'})
export const deleteScrim=(token,id)=>request(`/api/scrims/${id}`,token,{method:'DELETE'})
export const getManagedScrims=token=>request('/api/scrims/manage',token)
export const registerForScrim=(token,id,payload)=>request(`/api/scrims/${id}/register`,token,{method:'POST',body:JSON.stringify(payload)})
export const getMyRegistrations=token=>request('/api/registrations/me',token)
export const getScrimRegistrations=(token,id)=>request(`/api/organizer/scrims/${id}/registrations`,token)
