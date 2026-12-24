/// <reference types="vite/client" />
import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowRight, BarChart3, Eye, EyeOff, LockKeyhole, Package, Search, ShieldCheck } from 'lucide-react'
import { ApiError, exactMoney, getInventory, getMe, login } from './api'
import type { Identity, Product } from './api'
import { OwnerDashboard } from './App'
import { SignOut } from './SignOut'

const hostedDemo = import.meta.env.VITE_HOSTED_DEMO === "true"
const demos = hostedDemo ? [] : [
  {name:'Northline owner',email:'owner@northline.example',password:'NorthlineDemo7!'},
  {name:'Northline employee',email:'employee@northline.example',password:'EmployeeDemo7!'},
  {name:'Harbor owner',email:'owner@harbor.example',password:'HarborDemo7!'},
  {name:'Harbor employee',email:'employee@harbor.example',password:'HarborEmployee7!'},
]

function LoginScreen({onLogin}:{onLogin:(user:Identity)=>void}){
  const [email,setEmail]=useState('')
  const [password,setPassword]=useState('')
  const [show,setShow]=useState(false)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  return <main className="login-shell">
    <section className="login-brand-panel">
      <div className="brand login-brand"><span className="brand-icon"><BarChart3 size={26}/></span><span>bizpilot<span className="brand-accent">.</span><small>BUSINESS SUITE</small></span></div>
      <div className="login-intro"><span className="login-mark"><ShieldCheck size={32}/></span><h1>Your business.<br/>Your workspace.</h1><p>Manage inventory, sales and performance in your own business account.</p><div className="login-role-note"><LockKeyhole size={18}/> Day 9 · Authentication and access control</div></div>
      <p className="login-footnote">Local training environment. All businesses and records are fictional.</p>
    </section>
    <section className="login-form-panel"><div className="login-form-inner">
      <p className="login-kicker">BIZPILOT AI</p><h2>Sign in</h2><p className="muted login-subtitle">{hostedDemo ? "Enter your private demo credentials." : "Choose a demo account or enter its credentials."}</p>
      <form className="login-form" onSubmit={async e=>{
        e.preventDefault();setBusy(true);setError('')
        try{onLogin(await login(email,password))}catch(e){setError(e instanceof ApiError?e.message:'Cannot connect to the backend on port 8000.')}finally{setBusy(false)}
      }}>
        <label>Email<input type="email" autoComplete="username" value={email} onChange={e=>setEmail(e.target.value)} required maxLength={254} disabled={busy} placeholder="owner@northline.example"/></label>
        <label>Password<div className="password-wrap"><input type={show?'text':'password'} autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} required maxLength={256} disabled={busy}/><button type="button" aria-label={show?'Hide password':'Show password'} onClick={()=>setShow(v=>!v)}>{show?<EyeOff size={18}/>:<Eye size={18}/>}</button></div></label>
        {error&&<p className="notice error-notice" role="alert">{error}</p>}
        <button type="submit" className="primary login-submit" disabled={busy}>{busy?'Signing in…':'Sign in'}<ArrowRight size={17}/></button>
      </form>
      {!hostedDemo && <section className="demo-accounts"><h3>Demo accounts</h3><p>Select an account to fill in its public demonstration credentials.</p><div className="account-grid">{demos.map(d=><button className="demo-account" key={d.email} disabled={busy} onClick={()=>{setEmail(d.email);setPassword(d.password);setError('')}}>{d.name}<ArrowRight size={14}/></button>)}</div></section>}
    </div></section>
  </main>
}

function EmployeeWorkspace({user,onSignedOut}:{user:Identity;onSignedOut:()=>void}){
  const [data,setData]=useState<Product[]|null>(null)
  const [error,setError]=useState('')
  const [search,setSearch]=useState('')
  const [revision,setRevision]=useState(0)
  useEffect(()=>{
    const c=new AbortController();setError('')
    getInventory(user,c.signal).then(r=>{if(!c.signal.aborted)setData(r.products)})
      .catch(e=>{if(c.signal.aborted)return;if(e instanceof ApiError&&[401,403].includes(e.status))onSignedOut();else setError('Could not load inventory. Check the backend.')})
    return ()=>c.abort()
  },[user.userId,user.businessId,revision,onSignedOut])
  const products=data?.filter(p=>[p.name,p.sku,p.category].some(s=>s.toLowerCase().includes(search.toLowerCase())))??[]
  return <main className="employee-shell">
    <header className="employee-header"><div className="brand employee-brand"><span className="brand-icon"><BarChart3 size={24}/></span><span>bizpilot<span className="brand-accent">.</span><small>BUSINESS SUITE</small></span></div><div className="employee-account"><strong>{user.name}</strong><span>{user.businessName}</span></div><SignOut user={user} onSignedOut={onSignedOut}/></header>
    <div className="employee-content"><div className="employee-heading"><div><p className="date-line"><Package size={16}/> {user.businessName}</p><h1>Inventory</h1><p>Check available products and retail prices.</p></div><span className="demo-tag"><ShieldCheck size={15}/> Employee · read only</span></div>
      <div className="notice"><LockKeyhole size={16}/> Sales reports, customer records, stock changes and returns are owner-only.</div>
      {error&&<div role="alert" className="notice error-notice">{error}<button className="text-button" onClick={()=>setRevision(r=>r+1)}>Retry</button></div>}
      <section className="card"><div className="panel-head"><div><h2>Products</h2><p>{data?data.length+' products':'Loading inventory…'}</p></div><button className="text-button" onClick={()=>setRevision(r=>r+1)}>Refresh inventory</button></div><div className="filters"><label className="search"><Search size={17}/><input value={search} onChange={e=>setSearch(e.target.value)} aria-label="Search products" placeholder="Search products or SKU"/></label></div>
      <div className="table-scroll"><table><thead><tr><th>Product</th><th>SKU</th><th>Category</th><th>Retail price</th><th>Available</th><th>Status</th></tr></thead><tbody>{products.map(p=><tr key={p.id}><td className="strong">{p.name}</td><td>{p.sku}</td><td>{p.category}</td><td>{exactMoney(p.price)}</td><td>{p.available}</td><td><span className={'status '+(p.available===0?'out-of-stock':p.available<=p.threshold?'low-stock':'in-stock')}>{p.available===0?'Out of stock':p.available<=p.threshold?'Low stock':'In stock'}</span></td></tr>)}</tbody></table>{data&&products.length===0&&<p className="empty">No matching products.</p>}</div></section>
      <footer className="employee-footer">BizPilot AI · Day 9 local demo · No live business records</footer>
    </div>
  </main>
}

export default function AuthApp(){
  const [user,setUser]=useState<Identity|null>(null)
  const [checking,setChecking]=useState(true)
  const [error,setError]=useState('')
  const generation=useRef(0)
  const signedOut=useCallback(()=>{generation.current++;setUser(null);setChecking(false);setError('')},[])
  const signedIn=useCallback((identity:Identity)=>{generation.current++;setUser(identity);setChecking(false);setError('')},[])
  const check=useCallback(async(initial=false)=>{
    const g=++generation.current
    if(initial){setChecking(true);setError('')}
    try{
      const identity=await getMe()
      if(g!==generation.current)return
      setUser(old=>old&&old.userId===identity.userId&&old.businessId===identity.businessId&&old.role===identity.role?old:identity)
      setError('')
    }catch(e){
      if(g!==generation.current)return
      if(e instanceof ApiError&&e.status===401){setUser(null);setError('')}
      else if(initial){setError('Cannot reach the backend. Start FastAPI on port 8000.')}
    }finally{if(g===generation.current)setChecking(false)}
  },[])
  useEffect(()=>{
    void check(true)
    const focus=()=>{void check()}
    window.addEventListener('focus',focus)
    return ()=>{generation.current++;window.removeEventListener('focus',focus)}
  },[check])
  if(checking||error)return <main className="connection-screen"><div className="card connection-card"><h1>BizPilot AI</h1><p>{error||'Checking your session…'}</p>{error&&<button className="primary" onClick={()=>check(true)}>Retry connection</button>}</div></main>
  if(!user)return <LoginScreen onLogin={signedIn}/>
  const key=user.userId+':'+user.businessId+':'+user.role
  return user.role==='owner'?<OwnerDashboard key={key} user={user} onSignedOut={signedOut}/>:<EmployeeWorkspace key={key} user={user} onSignedOut={signedOut}/>
}
