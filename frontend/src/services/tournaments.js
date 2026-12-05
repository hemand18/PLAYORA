const API=import.meta.env.VITE_API_URL||import.meta.env.VITE_API_BASE_URL||'http://localhost:8000'
async function request(path,token,options={}){const res=await fetch(`${API}${path}`,{...options,headers:{...(token?{Authorization:`Bearer ${token}`}:{ }),'Content-Type':'application/json',...(options.headers||{})}});const data=await res.json().catch(()=>({}));if(!res.ok)throw new Error(data.detail||'Request failed');return data}
export const createTournament=(t,id,p)=>request(`/api/organizer/scrims/${id}/tournament`,t,{method:'POST',body:JSON.stringify(p)})
export const getTournament=(t,id)=>request(`/api/organizer/scrims/${id}/tournament`,t)
export const generateBracket=(t,id)=>request(`/api/organizer/tournaments/${id}/generate-bracket`,t,{method:'POST'})
export const advanceBracket=(t,id)=>request(`/api/organizer/tournaments/${id}/advance`,t,{method:'POST'})
export const updatePrize=(t,id,pid,p)=>request(`/api/organizer/tournaments/${id}/prizes/${pid}`,t,{method:'PATCH',body:JSON.stringify(p)})
export const getAnalytics=t=>request('/api/analytics/overview',t)
export const getMyTournaments=t=>request('/api/tournaments/me',t)
