const API=import.meta.env.VITE_API_URL||import.meta.env.VITE_API_BASE_URL||'http://localhost:8000'
async function request(path,token,options={}){const r=await fetch(`${API}${path}`,{...options,headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`,...options.headers}});const data=await r.json().catch(()=>({}));if(!r.ok)throw new Error(data.detail||'Billing request failed');return data}
export const getPlans=t=>request('/api/billing/plans',t)
export const getBillingMe=t=>request('/api/billing/me',t)
export const getTransactions=t=>request('/api/billing/wallet/transactions',t)
export const referral=t=>request('/api/billing/referral',t)
export const applyReferral=(t,code)=>request('/api/billing/referral/apply',t,{method:'POST',body:JSON.stringify({code})})
export const adminOverview=t=>request('/api/admin/monetization/overview',t)
export const adminPayments=t=>request('/api/admin/monetization/payments',t)
export const adminPromos=t=>request('/api/admin/monetization/promos',t)
export const createPromo=(t,data)=>request('/api/admin/monetization/promos',t,{method:'POST',body:JSON.stringify(data)})
export const togglePromo=(t,id,is_active)=>request(`/api/admin/monetization/promos/${id}`,t,{method:'PATCH',body:JSON.stringify({is_active})})
