import { useState } from 'react'
import type { Dashboard } from './api'

export type PendingOperation =
  | {kind:'sale';key:string;product_id:string;customer_id:number;quantity:number}
  | {kind:'return';key:string;orderId:string}

export function Operations({data,disabled,submit}:{data:Dashboard;disabled:boolean;submit:(op:PendingOperation)=>void}){
  const [product,setProduct]=useState(data.products[0]?.id??'')
  const [customer,setCustomer]=useState(data.customers[0]?.id??0)
  const [quantity,setQuantity]=useState('5')
  const [returnId,setReturnId]=useState('')
  const selected=data.products.find(p=>p.id===product)
  const returnable=data.orders.filter(o=>o.returnable)
  const chosenReturn=returnable.some(o=>o.id===returnId)?returnId:(returnable[0]?.id??'')
  const q=Number(quantity)
  const valid=Number.isInteger(q)&&q>0&&q<=10000&&!!selected&&customer>0
  return <section className="card full-panel">
    <div className="panel-head"><div><h2>Record demo transactions</h2><p>Fictional, immediately fulfilled sales only. No real payments or refunds.</p></div></div>
    <div className="operation-grid">
      <form className="operation-form" onSubmit={e=>{e.preventDefault();if(valid&&!disabled)submit({kind:'sale',key:crypto.randomUUID(),product_id:product,customer_id:customer,quantity:q})}}>
        <h3>Record completed demo sale</h3>
        <label>Product<select value={product} onChange={e=>setProduct(e.target.value)} disabled={disabled} aria-label="Sale product">{data.products.map(p=><option key={p.id} value={p.id}>{p.name} ({p.available} available)</option>)}</select></label>
        <label>Customer<select value={customer} onChange={e=>setCustomer(Number(e.target.value))} disabled={disabled} aria-label="Sale customer">{data.customers.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <label>Quantity<input type="number" min={1} max={10000} step={1} required value={quantity} onChange={e=>setQuantity(e.target.value)} disabled={disabled} aria-label="Sale quantity"/></label>
        <button className="primary" disabled={!valid||disabled} type="submit">Record demo sale</button>
      </form>
      <form className="operation-form" onSubmit={e=>{e.preventDefault();if(chosenReturn&&!disabled)submit({kind:'return',key:crypto.randomUUID(),orderId:chosenReturn})}}>
        <h3>Return a demo sale</h3>
        <p>Full, same-day return. Only newly recorded demo sales qualify, and all items must be assumed resellable.</p>
        <label>Order<select aria-label="Return order" value={chosenReturn} disabled={disabled||!returnable.length} onChange={e=>setReturnId(e.target.value)}>{returnable.length===0?<option value="">No eligible demo sales</option>:returnable.map(o=><option value={o.id} key={o.id}>{o.id} · {o.customer} · {o.quantity} units</option>)}</select></label>
        <button className="primary" type="submit" disabled={disabled||!chosenReturn}>Confirm full demo return</button>
      </form>
    </div>
  </section>
}
