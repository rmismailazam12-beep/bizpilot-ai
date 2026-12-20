import { useState } from 'react'
import { LogOut } from 'lucide-react'
import { ApiError, logout } from './api'
import type { Identity } from './api'

export function SignOut({user,onSignedOut,disabled=false}:{user:Identity;onSignedOut:()=>void;disabled?:boolean}){
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  return <div className="signout-control"><button className="signout-button" disabled={disabled||busy} onClick={async()=>{
    setBusy(true);setError('')
    try{await logout(user);onSignedOut()}catch(e){if(e instanceof ApiError&&e.status===401){onSignedOut()}else setError('Could not sign out. Retry.')}finally{setBusy(false)}
  }}><LogOut size={16}/><span>{busy?'Signing out…':'Sign out'}</span></button>{error&&<small role="alert">{error}</small>}</div>
}

