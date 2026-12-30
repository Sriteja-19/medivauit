"use client";

import {useEffect,useState} from "react";
import {AuthError} from "@/services/auth";
import type {Profile} from "@/services/patients";
import {personal,dashboard,exportCounts,type Ticket,type Report,type Step,type Kind} from "@/services/operations";

const kinds={support:"Account support",export:"Data export review",erasure:"Erasure review",security:"Sign out all sessions"};
const actions={reviewing:"Start review",closed:"Close case",referred:"Flag for manual follow-up",contained:"Revoke current sessions"};

function explain(reason:unknown){
  const code=reason instanceof AuthError?reason.status:0;
  if(code===401)window.location.replace("/login");
  if(code===403)return "Operator access unavailable. Check approval and unlock again.";
  if(code===409)return "An open request already exists or the case changed. Refresh to check.";
  if(code===412)return "Your profile changed. Reload this page.";
  return "Unable to confirm the result. Refresh to check your access.";
}

export function ServiceRequests({patient}:{patient:Profile}){
  const [items,setItems]=useState<Ticket[]|null>(null);
  const [kind,setKind]=useState<Kind>("support");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let current=true;
    personal(patient).then(data=>{if(current)setItems(data);})
      .catch(reason=>{if(current)setError(explain(reason));});
    return ()=>{current=false;};
  },[patient]);

  async function update(create=false,withdraw?:string){
    if(busy)return;
    if(create&&!window.confirm("Queue this private request? "+kinds[kind]))return;
    if(withdraw&&!window.confirm("Withdraw this request?"))return;
    setBusy(true);setError("");
    try{setItems(await personal(patient,create?kind:undefined,withdraw));}
    catch(reason){setError(explain(reason));setItems(null);}
    finally{setBusy(false);}
  }

  return <section className="panel requests" aria-label="Support and privacy">
    <div className="panel-head"><h2>Support and privacy</h2>
      <button disabled={busy} onClick={()=>void update()}>Refresh requests</button></div>
    <p className="note">Synthetic local queue. Privacy requests flag a manual review. No records are exported or erased. Earlier requests remain in the history.</p>
    {error&&<p role="alert" className="error">{error}</p>}
    {!items&&!error&&<p role="status">Loading requests...</p>}
    {items&&<>
      <label>Request type<select value={kind} disabled={busy} onChange={e=>setKind(e.target.value as Kind)}>
        {Object.entries(kinds).map(([value,name])=><option value={value} key={value}>{name}</option>)}
      </select></label>
      {kind==="security"&&<p>An operator can sign you out on all devices after review. This is not immediate. Use account recovery if your password is at risk.</p>}
      <button className="primary" disabled={busy} onClick={()=>void update(true)}>Queue request</button>
      <div aria-live="polite">{!items.length&&<p>No requests yet.</p>}
        {items.map(t=><div className="contact-row" key={t.id}>
          <div><strong>{kinds[t.kind]}</strong>
            <p>{new Date(t.created).toLocaleDateString("en-IN")} &middot; {t.status}</p>
            <code>{t.id}</code></div>
          {["open","reviewing"].includes(t.status)&&<button disabled={busy}
            onClick={()=>void update(false,t.id)}>Withdraw request</button>}
        </div>)}
      </div>
    </>}
  </section>;
}

export function Operations(){
  const [report,setReport]=useState<Report|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");

  useEffect(()=>{
    if(!report)return;
    const timer=setTimeout(()=>{
      setReport(null);setError("Operator session expired. Unlock again.");
    },Math.max(0,report.expires*1000-Date.now()));
    return ()=>clearTimeout(timer);
  },[report]);

  async function load(item?:Ticket,step?:Step,download=false){
    if(busy)return;
    if(step&&!window.confirm(actions[step]+" for "+item?.id+"?"))return;
    if(download&&!window.confirm("Download the three aggregate counts as JSON?"))return;
    setBusy(true);setError("");
    try{
      if(download)await exportCounts();
      else setReport(await dashboard(item,step));
    }catch(reason){setReport(null);setError(explain(reason));}
    finally{setBusy(false);}
  }

  return <section className="operations" aria-label="Platform operations">
    <div className="panel-head"><h2>Platform operations</h2>
      <button disabled={busy} onClick={()=>void load()}>{report?"Refresh operations":"Open operations"}</button></div>
    {busy&&<p role="status">Checking operator access...</p>}
    {error&&<p className="error" role="alert">{error}</p>}
    {report&&<>
      <p>Audited requests across the platform &middot; Last {report.hours} hours</p>
      <div className="outcome-counts">{Object.entries(report.outcomes).map(([key,count])=>
        <div key={key}><strong>{count}</strong>{key}</div>)}</div>
      <div className="form-buttons"><button disabled={busy} onClick={()=>void load(undefined,undefined,true)}>Export counts</button>
        <button disabled={busy} onClick={()=>setReport(null)}>Hide operations</button></div>
      <h3>Verification queue</h3>
      <p className="note">Up to 50 pending enrollments. Independently verify each membership and current key in the trusted review command.</p>
      {!report.pending.length&&<p>No pending enrollments.</p>}
      {report.pending.map(m=><div className="contact-row" key={m.id}>{m.kind} &middot; {m.role}<code>{m.id}</code></div>)}
      <h3>Support and privacy queue</h3>
      <p className="note">Oldest 50 active requests from other accounts. Flagging a case records a referral only. Session revocation signs the requester out everywhere.</p>
      <div aria-live="polite">
        {!report.cases.length&&<p>No active requests.</p>}
        {report.cases.map(t=><article className="contact-row" key={t.id}>
          <div><strong>{kinds[t.kind]}</strong><p>{new Date(t.created).toLocaleDateString("en-IN")} &middot; {t.status}</p>
            <code>{t.id}</code></div>
          {t.actions.map(step=><button key={step} disabled={busy} onClick={()=>void load(t,step)}>{actions[step]}</button>)}
        </article>)}
      </div>
    </>}
  </section>;
}
