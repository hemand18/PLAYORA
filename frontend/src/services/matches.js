const API=import.meta.env.VITE_API_URL||import.meta.env.VITE_API_BASE_URL||'http://localhost:8000'
async function request(path,token,options={}){const headers={...(token?{Authorization:`Bearer ${token}`}:{})};if(!(options.body instanceof FormData))headers['Content-Type']='application/json';const res=await fetch(`${API}${path}`,{...options,headers:{...headers,...(options.headers||{})}});const data=await res.json().catch(()=>({}));if(!res.ok)throw new Error(data.detail||'Request failed');return data}
export const getMyMatches=t=>request('/api/matches/me',t)
export const getLobby=(t,id)=>request(`/api/matches/${id}/lobby`,t)
export const getMatchResults=(t,id)=>request(`/api/matches/${id}/results`,t)
export const getLeaderboard=()=>request('/api/leaderboard')
export const getNotifications=t=>request('/api/notifications/me',t)
export const markNotificationRead=(t,id)=>request(`/api/notifications/${id}/read`,t,{method:'PATCH'})
export const getOrganizerMatches=(t,id)=>request(`/api/organizer/scrims/${id}/matches`,t)
export const createMatch=(t,id,p)=>request(`/api/organizer/scrims/${id}/matches`,t,{method:'POST',body:JSON.stringify(p)})
export const updateMatch=(t,id,p)=>request(`/api/organizer/matches/${id}`,t,{method:'PATCH',body:JSON.stringify(p)})
export const decideRegistration=(t,id,action)=>request(`/api/organizer/registrations/${id}/decision`,t,{method:'POST',body:JSON.stringify({action})})
export async function submitResults(t,id,results,file){const form=new FormData();form.append('results_json',JSON.stringify(results));if(file)form.append('screenshot',file);return request(`/api/organizer/matches/${id}/results`,t,{method:'POST',body:form})}
