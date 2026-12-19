// All amounts are integer USD cents. This is fictional data, not a live backend.
export type Product = { id: string; name: string; category: string; sku: string; price: number; cost: number; available: number; threshold: number; tone: string }
export type Status = 'Completed' | 'Processing' | 'Returned' | 'Cancelled'
export type Order = { id: string; day: number; customer: string; productId: string; quantity: number; unitPrice: number; unitCost: number; discount: number; status: Status }
export const AS_OF = '2026-12-18'
export const products: Product[] = [
  {id:'P01',name:'Essential Crew Tee',category:'Tops',sku:'NL-TEE-01',price:3200,cost:1300,available:186,threshold:30,tone:'sand'},
  {id:'P02',name:'Relaxed Denim',category:'Bottoms',sku:'NL-DEN-02',price:7800,cost:3400,available:72,threshold:20,tone:'blue'},
  {id:'P03',name:'Coastal Linen Shirt',category:'Tops',sku:'NL-LIN-03',price:6400,cost:2850,available:9,threshold:20,tone:'sage'},
  {id:'P04',name:'Everyday Overshirt',category:'Outerwear',sku:'NL-OVR-04',price:8900,cost:4200,available:16,threshold:25,tone:'rust'},
  {id:'P05',name:'Studio Tote',category:'Accessories',sku:'NL-TOT-05',price:2800,cost:1000,available:104,threshold:20,tone:'purple'},
  {id:'P06',name:'Wide Leg Trousers',category:'Bottoms',sku:'NL-TRS-06',price:7200,cost:3100,available:0,threshold:15,tone:'charcoal'},
  {id:'P07',name:'Merino Knit',category:'Knitwear',sku:'NL-KNT-07',price:9800,cost:4800,available:45,threshold:15,tone:'sand'},
  {id:'P08',name:'Classic Cap',category:'Accessories',sku:'NL-CAP-08',price:2400,cost:850,available:130,threshold:25,tone:'blue'},
]
export const customers = ['Olivia Bennett','Noah Brooks','Amelia Clarke','Liam Foster','Isla Morgan','Ethan Hayes','Mia Parker','Jack Wilson','Grace Taylor','Leo Quinn','Sofia Reed','Oscar Miller']
export const orders: Order[] = []
// Deterministic demo: 180 days, including the periods needed for comparisons.
for(let day=179;day>=0;day--){
  const count=3+((day*7+3)%5)+(day<30?2:day<90?1:0)
  for(let j=0;j<count;j++){
    const i=orders.length
    const p=products[(day*13+j*5)%products.length]
    const qty=1+((day+j*2)%3)
    const status:Status=i%23===0?'Returned':i%41===0?'Cancelled':day<4&&j===0?'Processing':'Completed'
    orders.push({id:'BP-'+String(1001+i),day,customer:customers[(day*3+j*7)%customers.length],productId:p.id,quantity:qty,unitPrice:p.price,unitCost:p.cost,discount:i%9===0?Math.round(qty*p.price*.1):0,status})
  }
}
export const money=(cents:number)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format(cents/100)
export const exactMoney=(cents:number)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(cents/100)
export function dateAt(day:number){const d=new Date(AS_OF+'T12:00:00Z');d.setUTCDate(d.getUTCDate()-day);return d}
export const shortDate=(day:number)=>dateAt(day).toLocaleDateString('en-US',{month:'short',day:'numeric',timeZone:'UTC'})
export const orderTotal=(o:Order)=>o.quantity*o.unitPrice-o.discount
export function rangeOrders(items:Order[],days:number,offset=0){return items.filter(o=>o.day>=offset&&o.day<offset+days)}
export function summarize(items:Order[]){
  // Demo returns are full, credited and resellable, on the order date.
  // Real version will use separate dated sales/return events and cost reversals.
  const sales=items.filter(o=>o.status==='Completed')
  const netSales=sales.reduce((sum,o)=>sum+orderTotal(o),0)
  const cogs=sales.reduce((sum,o)=>sum+o.quantity*o.unitCost,0)
  return {netSales,grossProfit:netSales-cogs,completed:sales.length,returned:items.filter(o=>o.status==='Returned').length}
}
export function delta(current:number,previous:number){return previous===0?null:(current-previous)/previous*100}
export function salesSeries(items:Order[],days:number){
  const bins=days===7?7:days===30?6:9
  return Array.from({length:bins},(_,index)=>{
    const start=Math.floor(index*days/bins)
    const end=Math.floor((index+1)*days/bins)
    const offset=days-end
    const cur=summarize(rangeOrders(items,end-start,offset))
    const prev=summarize(rangeOrders(items,end-start,offset+days))
    return {label:shortDate(days-start-1),current:cur.netSales,previous:prev.netSales}
  })
}
export function bestProducts(items:Order[],catalog=products){
  return catalog.map(p=>({...p,units:items.filter(o=>o.productId===p.id&&o.status==='Completed').reduce((n,o)=>n+o.quantity,0)})).sort((a,b)=>b.units-a.units)
}
export function customerStats(items:Order[]){
  return customers.map(name=>{const sales=items.filter(o=>o.customer===name&&o.status==='Completed');return{name,orders:sales.length,spend:summarize(sales).netSales}}).sort((a,b)=>b.spend-a.spend)
}
