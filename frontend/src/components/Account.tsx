"use client";
import Link from "next/link";
import {useEffect,useState} from "react";
import {AuthError,renew,submit} from "@/services/auth";
import {Brand} from "./Site";
import Dashboard from "./Dashboard";

export default function Account({state}:{state:"active"|"renew"|"offline"}) {
  const [status,setStatus]=useState(state);
  const [pending,setPending]=useState(false);
  const [error,setError]=useState(false);
  useEffect(()=>{
    let live=true;
    const check=()=>renew().then(()=>{
      if(live) setStatus("active");
    }).catch(err=>{
      if(!live) return;
      if(err instanceof AuthError && err.status===401) window.location.replace("/login");
      else setStatus("offline");
    });
    if(state==="renew") check();
    const timer=setInterval(check,60000);
    const channel=new BroadcastChannel("mv-account");
    channel.onmessage=()=>window.location.reload();
    const restore=(event:PageTransitionEvent)=>{if(event.persisted) window.location.reload();};
    window.addEventListener("pageshow",restore);
    window.addEventListener("focus",check);
    return ()=>{live=false;channel.close();clearInterval(timer);window.removeEventListener("focus",check);window.removeEventListener("pageshow",restore);};
  },[state]);

  async function logout(){
    setPending(true);
    try {
      await submit("logout");
      new BroadcastChannel("mv-account").postMessage("changed");
      window.location.replace("/login");
    } catch(err) {
      if(err instanceof AuthError && err.status===401) window.location.replace("/login");
      else {setError(true);setPending(false);}
    }
  }

  if(status==="active") return <Dashboard signOut={<>
    <button className="exit" disabled={pending} onClick={logout}>{pending?"Signing out…":"Sign out"}</button>
    {error && <p role="alert" className="error">Sign-out failed. Please retry.</p>}
  </>}/>;
  return <main className="account"><div className="account-box">
    <Brand/>
    {status==="renew" ? <h1 role="status">Checking your session…</h1> :
    <><h1>Service unavailable</h1><p role="alert">We couldn’t verify your session.</p>
      <button className="cta wide" onClick={()=>window.location.reload()}>Try again</button></>}
    <Link href="/" className="alternate">Back to overview</Link>
  </div></main>;
}
