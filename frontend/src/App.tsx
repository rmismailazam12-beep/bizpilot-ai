import { useMemo, useState } from 'react'
import { Activity, ArrowDownRight, ArrowRight, ArrowUpRight, BarChart3, Box, CalendarDays, ChevronDown, CircleDollarSign, ClipboardList, Download, LayoutGrid, Lightbulb, Menu, Package, Search, Shirt, Sparkles, Users, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { AS_OF, bestProducts, customerStats, delta, exactMoney, money, orders, orderTotal, products, rangeOrders, salesSeries, shortDate, summarize } from './data'
import type { Order, Product } from './data'

const nav=[{key:'overview',label:'Overview',icon:LayoutGrid},{key:'inventory',label:'Inventory',icon:Package},{key:'orders',label:'Orders',icon:ClipboardList},{key:'customers',label:'Customers',icon:Users},{key:'reports',label:'Reports',icon:BarChart3},{key:'insights',label:'Insights',icon:Sparkles}] as const
type Page=typeof nav[number]['key']
const pageDetails:Record<Page,{title:string;sub:string}>={
  overview:{title:'Business overview',sub:'Here’s how your store is performing.'},
  inventory:{title:'Inventory',sub:'View stock availability, product prices and reorder thresholds.'},
  orders:{title:'Orders',sub:'Browse fictional orders and their current status.'},
  customers:{title:'Customers',sub:'Understand purchasing activity for the selected period.'},
  reports:{title:'Sales reports',sub:'Compare your store’s performance across periods.'},
  insights:{title:'Business insights',sub:'Explore rule-based observations from your fictional data.'},
}
const iconFor=(p:Product)=>p.category==='Accessories'?Box:Shirt
function ProductMark({p}:{p:Product}){const Icon=iconFor(p);return <span className={'product-mark '+p.tone}><Icon size={19} strokeWidth={1.7}/></span>}
function Badge({status}:{status:string}){return <span className={'status '+status.toLowerCase().replaceAll(' ','-')}><span className="status-dot"/>{status}</span>}
function Trend({value}:{value:number|null}){if(value===null)return <span className="muted">No prior sales</span>;return <span className={'trend '+(value<0?'negative':'positive')}>{value<0?<ArrowDownRight size={14}/>:<ArrowUpRight size={14}/>} {Math.abs(value).toFixed(1)}%</span>}
function Stat({label,value,icon:Icon,note,change}:{label:string;value:string;icon:LucideIcon;note:string;change?:number|null}){
  return <article className="stat card"><div className="stat-top"><span>{label}</span><span className="stat-icon"><Icon size={19} strokeWidth={1.8}/></span></div><strong>{value}</strong><div className="stat-note">{change!==undefined&&<Trend value={change}/>}<span>{note}</span></div></article>
}
function SalesChart({days}:{days:number}){
  const series=salesSeries(orders,days)
  const max=Math.max(...series.flatMap(s=>[s.current,s.previous]),100)
  return <div className="card chart-panel"><div className="panel-head"><div><h2>Sales performance</h2><p>Net sales compared with prior period</p></div><div className="legend"><span><i/> Current</span><span><i className="old"/> Previous</span></div></div>
    <div className="chart-body"><div className="ylabels">{[1,.75,.5,.25,0].map(v=><span key={v}>{money(max*v)}</span>)}</div><div className="plot"><div className="gridlines">{[0,1,2,3,4].map(i=><span key={i}/>)}</div><div className="bar-groups">{series.map((s,i)=><div className="bar-group" key={i}><div className="bars"><div className="bar old-bar" style={{height:(s.previous/max*100)+'%'}} title={'Previous: '+exactMoney(s.previous)}/><div className="bar current-bar" style={{height:(s.current/max*100)+'%'}} title={'Current: '+exactMoney(s.current)}/></div><span className="x-label">{s.label}</span></div>)}</div></div></div>
    <div className="chart-caption">Each group represents {days===7?'one day':days===30?'five days':'ten days'}; hover over bars for exact demo values.</div>
  </div>
}
function OrdersTable({items,limit}:{items:Order[];limit?:number}){const rows=limit?items.slice(0,limit):items;return <div className="table-scroll"><table><thead><tr><th>Order</th><th>Customer</th><th>Date</th><th>Status</th><th className="align-right">Order total</th></tr></thead><tbody>{rows.map(o=><tr key={o.id}><td className="strong">#{o.id}</td><td>{o.customer}</td><td className="muted">{shortDate(o.day)}</td><td><Badge status={o.status}/></td><td className="align-right strong">{exactMoney(orderTotal(o))}</td></tr>)}</tbody></table>{rows.length===0&&<div className="empty">No orders found.</div>}</div>}
export default function App(){
  const [page,setPage]=useState<Page>('overview')
  const [days,setDays]=useState(30)
  const [search,setSearch]=useState('')
  const [status,setStatus]=useState('All statuses')
  const [stockFilter,setStockFilter]=useState('All products')
  const [menu,setMenu]=useState(false)
  const [exported,setExported]=useState(false)
  const current=useMemo(()=>rangeOrders(orders,days).slice().reverse(),[days])
  const summary=summarize(current)
  const prior=summarize(rangeOrders(orders,days,days))
  const low=products.filter(p=>p.available<=p.threshold).sort((a,b)=>a.available-b.available)
  const stock=products.reduce((s,p)=>s+p.available,0)
  const winners=bestProducts(current)
  const details=pageDetails[page]
  const normalized=search.trim().toLowerCase()
  const filteredProducts=products.filter(p=>(stockFilter==='All products'||(stockFilter==='Low stock'&&p.available>0&&p.available<=p.threshold)||(stockFilter==='Out of stock'&&p.available===0))&&[p.name,p.sku,p.category].some(s=>s.toLowerCase().includes(normalized)))
  const filteredOrders=current.filter(o=>(status==='All statuses'||o.status===status)&&[o.id,o.customer,o.status].some(s=>s.toLowerCase().includes(normalized)))
  const filteredCustomers=customerStats(current).filter(c=>c.name.toLowerCase().includes(normalized))
  function navigate(next:Page){setPage(next);setSearch('');setStatus('All statuses');setStockFilter('All products');setMenu(false);setExported(false)}
  function exportReport(){
    const csv=['Metric,Value USD or count','Period days,'+days,'Net sales,'+(summary.netSales/100).toFixed(2),'Gross profit,'+(summary.grossProfit/100).toFixed(2),'Completed orders,'+summary.completed,'Returned orders,'+summary.returned,'Available stock units,'+stock].join('\n')
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8;'}));const a=document.createElement('a');a.href=url;a.download='bizpilot-demo-report-'+days+'days.csv';a.click();URL.revokeObjectURL(url);setExported(true)
  }
  const metricCards=<div className="metrics"><Stat label="Net sales" value={money(summary.netSales)} icon={CircleDollarSign} change={delta(summary.netSales,prior.netSales)} note="vs prior period"/><Stat label="Gross profit" value={money(summary.grossProfit)} icon={Activity} change={delta(summary.grossProfit,prior.grossProfit)} note="vs prior period"/><Stat label="Available stock" value={stock.toLocaleString()} icon={Package} note={low.length+' products need attention'}/><Stat label="Returned orders" value={String(summary.returned)} icon={ArrowDownRight} note={summary.completed+' completed orders'}/></div>
  const attention=<section className="card attention"><div className="panel-head"><div><h2>Stock alerts</h2><p>At or below reorder level</p></div><span className="alert-count">{low.length}</span></div><div className="alert-list">{low.map(p=><div className="alert-row" key={p.id}><ProductMark p={p}/><div className="grow"><strong>{p.name}</strong><span>{p.sku}</span></div><div className="stock-num"><strong>{p.available} left</strong><span>Min. {p.threshold}</span></div></div>)}</div><button className="text-button" onClick={()=>navigate('inventory')}>View inventory <ArrowRight size={15}/></button></section>
  const insights=<div className="insight-grid"><section className="card insight"><span className="insight-icon"><Sparkles size={20}/></span><h3>Sales opportunity</h3><p>{winners[0].name} is the top product by units sold ({winners[0].units}). Consider reviewing stock and demand before planning a promotion.</p></section><section className="card insight"><span className="insight-icon"><Package size={20}/></span><h3>Inventory attention</h3><p>{low.length} items are at or below reorder thresholds. {low[0].name} has {low[0].available} units available; investigate before placing a purchase order.</p></section><section className="card insight"><span className="insight-icon"><BarChart3 size={20}/></span><h3>Gross margin</h3><p>{summary.netSales>0?(100*summary.grossProfit/summary.netSales).toFixed(1):'0'}% of net sales remains after product cost. Operating expenses are not included, so this is not net profit.</p></section></div>
  return <div className="app-shell">
    {menu&&<button aria-label="Close menu" className="backdrop" onClick={()=>setMenu(false)}/>}
    <aside className={'sidebar '+(menu?'open':'')}><div className="brand"><span className="brand-icon"><BarChart3 size={26} strokeWidth={2.5}/></span><span>bizpilot<span className="brand-accent">.</span><small>BUSINESS SUITE</small></span><button className="mobile-close" onClick={()=>setMenu(false)} aria-label="Close navigation"><X size={20}/></button></div>
    <div className="workspace"><span className="workspace-icon">N</span><div><strong>Northline Outfitters</strong><span>Demo workspace</span></div></div>
    <nav aria-label="Main navigation"><div className="nav-label">WORKSPACE</div>{nav.map(({key,label,icon:Icon})=><button className={'nav-item '+(page===key?'active':'')} aria-current={page===key?'page':undefined} key={key} onClick={()=>navigate(key)}><Icon size={19} strokeWidth={1.8}/><span>{label}</span>{page===key&&<span className="active-dot"/>}</button>)}</nav>
    <div className="sidebar-footer"><span className="avatar">RI</span><div><strong>Raees Ismail</strong><span>Owner view · demo</span></div></div></aside>
    <main className="main"><header className="topbar"><button className="mobile-menu" aria-label="Open navigation" onClick={()=>setMenu(true)}><Menu size={24}/></button><div className="breadcrumb">Workspace <span>/</span> <strong>{nav.find(n=>n.key===page)?.label}</strong></div><div className="demo-tag"><span/> Fictional data</div></header>
    <div className="content"><div className="page-heading"><div><p className="date-line"><CalendarDays size={14}/> Demo as of {AS_OF}</p><h1>{details.title}</h1><p>{details.sub}</p></div><div className="actions"><label className="select-wrap"><CalendarDays size={16}/><select aria-label="Date range" value={days} onChange={e=>{setDays(Number(e.target.value));setExported(false)}}><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option></select><ChevronDown size={14}/></label><button className="primary" onClick={exportReport}><Download size={17}/> Export report</button></div></div>
    {exported&&<p role="status" className="notice">Demo report download requested for the last {days} days.</p>}
    {page==='overview'&&<>{metricCards}<div className="dashboard-grid"><SalesChart days={days}/>{attention}</div><div className="card recent"><div className="panel-head"><div><h2>Recent orders</h2><p>Latest transactions in the selected period</p></div><button className="text-button" onClick={()=>navigate('orders')}>View all orders <ArrowRight size={15}/></button></div><OrdersTable items={current} limit={5}/></div></>}
    {page==='inventory'&&<section className="card full-panel"><div className="panel-head"><div><h2>Products</h2><p>{products.length} products · Current stock snapshot (not date-filtered)</p></div></div><div className="filters"><label className="search"><Search size={17}/><input aria-label="Search products" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search product or SKU"/></label><select aria-label="Filter stock" value={stockFilter} onChange={e=>setStockFilter(e.target.value)}><option>All products</option><option>Low stock</option><option>Out of stock</option></select></div><div className="table-scroll"><table><thead><tr><th>Product</th><th>Category</th><th>Unit price</th><th>Available</th><th>Reorder at</th><th>Stock status</th></tr></thead><tbody>{filteredProducts.map(p=><tr key={p.id}><td><div className="product-cell"><ProductMark p={p}/><div><strong>{p.name}</strong><small>{p.sku}</small></div></div></td><td>{p.category}</td><td>{exactMoney(p.price)}</td><td>{p.available}</td><td>{p.threshold}</td><td><Badge status={p.available===0?'Out of stock':p.available<=p.threshold?'Low stock':'In stock'}/></td></tr>)}</tbody></table>{!filteredProducts.length&&<div className="empty">No products match your search.</div>}</div></section>}
    {page==='orders'&&<section className="card full-panel"><div className="panel-head"><div><h2>Order history</h2><p>{current.length} orders in period · Returned totals are original order amounts</p></div></div><div className="filters"><label className="search"><Search size={17}/><input aria-label="Search orders" placeholder="Search order or customer" value={search} onChange={e=>setSearch(e.target.value)}/></label><select aria-label="Order status" value={status} onChange={e=>setStatus(e.target.value)}>{['All statuses','Completed','Processing','Returned','Cancelled'].map(s=><option key={s}>{s}</option>)}</select></div><OrdersTable items={filteredOrders}/></section>}
    {page==='customers'&&<section className="card full-panel"><div className="panel-head"><div><h2>Customer activity</h2><p>Fictional customer records · Completed sales only</p></div></div><div className="filters"><label className="search"><Search size={17}/><input aria-label="Search customers" placeholder="Search customers" value={search} onChange={e=>setSearch(e.target.value)}/></label></div><div className="table-scroll"><table><thead><tr><th>Customer</th><th>Completed orders</th><th className="align-right">Net spending</th></tr></thead><tbody>{filteredCustomers.map(c=><tr key={c.name}><td className="strong">{c.name}</td><td>{c.orders}</td><td className="align-right">{exactMoney(c.spend)}</td></tr>)}</tbody></table>{!filteredCustomers.length&&<div className="empty">No customers match your search.</div>}</div></section>}
    {page==='reports'&&<>{metricCards}<SalesChart days={days}/><section className="card full-panel"><div className="panel-head"><div><h2>Product performance</h2><p>Ranked by completed units in the selected period</p></div></div><div className="table-scroll"><table><thead><tr><th>Product</th><th>Units sold</th><th>Net sales</th></tr></thead><tbody>{winners.map(p=><tr key={p.id}><td>{p.name}</td><td>{p.units}</td><td>{exactMoney(summarize(current.filter(o=>o.productId===p.id)).netSales)}</td></tr>)}</tbody></table></div></section></>}
    {page==='insights'&&<><div className="notice insight-notice"><Lightbulb size={18}/> Rule-based demonstration only. Live AI integration is planned for a later milestone.</div>{insights}</>}
    <footer>BizPilot AI · Day 5 frontend prototype · No live business records or payments</footer></div></main></div>
}
