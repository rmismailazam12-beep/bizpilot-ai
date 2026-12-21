import {useEffect,useRef,useState} from 'react'
import {ArrowUpRight, BarChart3, CheckCircle2, LockKeyhole, Package, Send, Sparkles, TrendingUp, Undo2} from 'lucide-react'
import {ApiError,askAssistant,getAssistantStatus} from './api'
import type {AssistantResult,AssistantStatus,Identity} from './api'

const prompts=[
  {question:'How are my sales changing?',icon:TrendingUp},
  {question:'Which products should I restock?',icon:Package},
  {question:'Which products generate the most gross profit?',icon:BarChart3},
  {question:'Summarize my business',icon:Sparkles},
  {question:'How many returns are recorded?',icon:Undo2},
]
const modeLabel={local:'Local report · rules-based',openai:'OpenAI explanation','local-fallback':'Local report · fallback',refused:'Outside report scope'}

export function Assistant({user,days,onSignedOut}:{user:Identity;days:number;onSignedOut:()=>void}){
  const [config,setConfig]=useState<AssistantStatus|null>(null)
  const [question,setQuestion]=useState('')
  const [asked,setAsked]=useState('')
  const [mode,setMode]=useState<'local'|'openai'>('local')
  const [result,setResult]=useState<AssistantResult|null>(null)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const active=useRef<AbortController|null>(null)
  useEffect(()=>{
    const c=new AbortController()
    getAssistantStatus(user,c.signal).then(setConfig).catch(e=>{
      if(c.signal.aborted)return
      if(e instanceof ApiError&&[401,403].includes(e.status))onSignedOut()
      else setError('Unable to check assistant configuration. Retry after checking the backend.')
    })
    return ()=>{c.abort();active.current?.abort()}
  },[user.userId,user.businessId,onSignedOut])
  async function submit(value:string){
    if(busy||!value.trim())return
    const controller=new AbortController()
    active.current=controller
    setAsked(value.trim());setQuestion('');setBusy(true);setResult(null);setError('')
    try{
      const next=await askAssistant(user,value.trim(),days,mode,controller.signal)
      if(!controller.signal.aborted)setResult(next)
    }catch(e){
      if(controller.signal.aborted)return
      if(e instanceof ApiError&&[401,403].includes(e.status))onSignedOut()
      else setError(e instanceof ApiError?e.message:'Assistant unavailable. Check the backend and try again.')
    }finally{
      if(!controller.signal.aborted)setBusy(false)
    }
  }
  return <div className="assistant-layout">
    <section className="card assistant-intro">
      <div className="assistant-intro-top"><div className="assistant-mark"><Sparkles size={27}/></div><div><h2>Ask about your business</h2><p>Last {days} days · verified database figures</p></div></div>
      <p className="assistant-lead">Explore sales, profitability and inventory with explanations based on your own business records.</p>
      <div className="assistant-prompts">{prompts.map(({question,icon:Icon})=><button type="button" key={question} disabled={busy} onClick={()=>submit(question)}><Icon size={17}/><span>{question}</span><ArrowUpRight size={15}/></button>)}</div>
      <form className="assistant-form" onSubmit={e=>{e.preventDefault();submit(question)}}>
        <label htmlFor="assistant-question">Your question</label>
        <div className="assistant-input"><input id="assistant-question" placeholder="e.g. What is my gross profit?" maxLength={500} value={question} onChange={e=>setQuestion(e.target.value)} disabled={busy}/><button className="primary" type="submit" disabled={busy||!question.trim()}><Send size={17}/> Ask</button></div>
        <div className="assistant-mode"><label htmlFor="assistant-mode">Explanation mode</label><select id="assistant-mode" value={mode} disabled={busy} onChange={e=>setMode(e.target.value==='openai'?'openai':'local')}><option value="local">Local report (free, no LLM)</option><option value="openai" disabled={!config?.openaiConfigured}>OpenAI API {config?.openaiConfigured?'(paid usage)':'(not configured)'}</option></select></div>
        {mode==='openai'&&<p className="assistant-note">Sending a limited aggregate demo report to {config?.model}. API usage may cost money. Customer records and your typed question are not sent.</p>}
      </form>
    </section>
    <section className="card assistant-boundary"><LockKeyhole size={20}/><div><h3>Read-only by design</h3><p>Owner access only. The assistant can explain results but cannot change stock, issue refunds, access another company or make transactions.</p></div></section>
    {(asked||error)&&<section className="card assistant-response" aria-live="polite">
      {asked&&<div className="assistant-question">{asked}</div>}
      {busy&&<p role="status" className="assistant-note">Reading your business report…</p>}
      {error&&<p role="alert" className="notice error-notice">{error}</p>}
      {result&&<>
        <div className="assistant-answer-head"><Sparkles size={19}/><h2>{modeLabel[result.mode]}</h2></div>
        {result.warning&&<p className="notice">{result.warning}</p>}
        <p className="assistant-answer">{result.answer}</p>
        {result.mode==='openai'&&<p className="assistant-note">Model-generated interpretation. Check the figures below before acting.</p>}
        {!!result.facts.length&&<><h3 className="assistant-facts-heading"><CheckCircle2 size={18}/> Verified figures</h3><p className="assistant-note">Backend calculations · demo as of {result.asOf}</p><div className="assistant-facts">{result.facts.map(f=><div key={f.label}><span>{f.label}</span><strong>{f.value}</strong></div>)}</div></>}
        {!!result.recommendations.length&&<><h3>Recommended review steps</h3><ul className="assistant-recommendations">{result.recommendations.map(r=><li key={r}>{r}</li>)}</ul></>}
      </>}
    </section>}
  </div>
}
