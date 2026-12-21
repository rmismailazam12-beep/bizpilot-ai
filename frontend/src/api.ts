// Browser-facing types. The backend is authoritative for business calculations.
export type Product = { id:string; name:string; category:string; sku:string; price:number; available:number; threshold:number; tone:string }
export type Order = { id:string; day:number; customer:string; productId:string; quantity:number; total:number; status:string; returnable:boolean }
export type Summary = { netSales:number; grossProfit:number; completed:number; returned:number }
export type Series = { label:string; current:number; previous:number }[]
export type Dashboard = {
  asOf:string; currency:string; days:number; summary:Summary; prior:Summary; stock:number;
  products:Product[]; orders:Order[]; customers:{id:number;name:string;orders:number;spend:number}[];
  winners:{id:string;name:string;units:number;netSales:number}[]; series:Series;
}
export type Identity={userId:number;email:string;name:string;businessId:number;businessName:string;role:'owner'|'employee'}
export type OperationResult = {orderId:string;status:string;quantity:number;total:number}
export class ApiError extends Error {
  constructor(public status:number, message:string){super(message)}
}
async function request<T>(url:string,init?:RequestInit):Promise<T>{
  const response=await fetch(url,{...init,headers:{'Content-Type':'application/json',...init?.headers},cache:'no-store',credentials:'same-origin'})
  if(!response.ok){
    const data=await response.json().catch(()=>null)
    const detail=typeof data?.detail==='string'?data.detail:('Request failed ('+response.status+').')
    throw new ApiError(response.status,detail)
  }
  return response.json() as Promise<T>
}
const context=(user:Identity)=>({'X-BizPilot-Context':user.userId+':'+user.businessId})
export const getMe=(signal?:AbortSignal)=>request<Identity>('/api/me',{signal})
export const login=(email:string,password:string)=>request<Identity>('/api/auth/login',{method:'POST',body:JSON.stringify({email,password})})
export const logout=(user:Identity)=>request<{status:string}>('/api/auth/logout',{method:'POST',headers:context(user)})
export const getDashboard=(days:number,user:Identity,signal?:AbortSignal)=>request<Dashboard>('/api/dashboard?days='+days,{signal,headers:context(user)})
export const getInventory=(user:Identity,signal?:AbortSignal)=>request<{products:Product[]}>('/api/inventory',{signal,headers:context(user)})
export const createSale=(user:Identity,body:{product_id:string;customer_id:number;quantity:number;operation_key:string})=>request<OperationResult>('/api/demo/sales',{method:'POST',headers:context(user),body:JSON.stringify(body)})
export const returnSale=(user:Identity,id:string,key:string)=>request<OperationResult>('/api/demo/sales/'+encodeURIComponent(id)+'/return',{method:'POST',headers:context(user),body:JSON.stringify({operation_key:key})})
export const money=(cents:number)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format(cents/100)
export const exactMoney=(cents:number)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(cents/100)
export const delta=(current:number,previous:number)=>previous===0?null:100*(current-previous)/previous
export function shortDate(day:number,asOf:string){const d=new Date(asOf+'T12:00:00Z');d.setUTCDate(d.getUTCDate()-day);return d.toLocaleDateString('en-US',{month:'short',day:'numeric',timeZone:'UTC'})}

export type AssistantStatus = {openaiConfigured:boolean;model:string}
export type AssistantResult = {mode:'local'|'openai'|'local-fallback'|'refused';topic:string|null;days:number;asOf:string;answer:string;facts:{label:string;value:string}[];recommendations:string[];warning:string|null}
export const getAssistantStatus=(user:Identity,signal?:AbortSignal)=>request<AssistantStatus>('/api/assistant/status',{headers:context(user),signal})
export const askAssistant=(user:Identity,question:string,days:number,mode:'local'|'openai',signal?:AbortSignal)=>request<AssistantResult>('/api/assistant/ask',{method:'POST',headers:context(user),body:JSON.stringify({question,days,mode}),signal})
