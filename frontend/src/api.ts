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
export type OperationResult = {orderId:string;status:string;quantity:number;total:number}
export class ApiError extends Error {
  constructor(public status:number, message:string){super(message)}
}
async function request<T>(url:string,init?:RequestInit):Promise<T>{
  const response=await fetch(url,{...init,headers:{'Content-Type':'application/json',...init?.headers},cache:'no-store'})
  if(!response.ok){
    const data=await response.json().catch(()=>null)
    const detail=typeof data?.detail==='string'?data.detail:('Request failed ('+response.status+').')
    throw new ApiError(response.status,detail)
  }
  return response.json() as Promise<T>
}
export const getDashboard=(days:number,signal?:AbortSignal)=>request<Dashboard>('/api/dashboard?days='+days,{signal})
export const createSale=(body:{product_id:string;customer_id:number;quantity:number;operation_key:string})=>request<OperationResult>('/api/demo/sales',{method:'POST',body:JSON.stringify(body)})
export const returnSale=(id:string,key:string)=>request<OperationResult>('/api/demo/sales/'+encodeURIComponent(id)+'/return',{method:'POST',body:JSON.stringify({operation_key:key})})
export const money=(cents:number)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format(cents/100)
export const exactMoney=(cents:number)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(cents/100)
export const delta=(current:number,previous:number)=>previous===0?null:100*(current-previous)/previous
export function shortDate(day:number,asOf:string){const d=new Date(asOf+'T12:00:00Z');d.setUTCDate(d.getUTCDate()-day);return d.toLocaleDateString('en-US',{month:'short',day:'numeric',timeZone:'UTC'})}
