"use client";

import {useEffect,useState,type FormEvent} from "react";
import {AuthError} from "@/services/auth";
import {dashboard,change,download,type FamilyData,type Relationship} from "@/services/caregivers";

function explain(reason:unknown){
  if(reason instanceof AuthError){
    if(reason.status===401)window.location.replace("/login");
    if(reason.status===403)return "Verification failed or access has ended.";
    if(reason.status===404)return "This invitation or document is unavailable.";
    if(reason.status===409)return "Check for an existing invitation, the two-person limit or expired access.";
    if(reason.status===422)return "Check the test address, duration and document selection.";
    if(reason.status===429)return "Too many attempts. Wait a minute and retry.";
  }
  return "Could not verify family access. Refresh to try again.";
}
const live=(item:Relationship)=>item.status==="active"||item.status==="pending";

export default function Family(){
  const [data,setData]=useState<FamilyData>();
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState("");
  const [error,setError]=useState("");
  const [form,setForm]=useState(false);
  const [activity,setActivity]=useState(false);
  const [refresh,setRefresh]=useState(0);
  useEffect(()=>{
    let current=true;
    let timer:number|undefined;
    dashboard().then(result=>{
      if(!current)return;
      setData(result);
      const times=result.items.filter(live).flatMap(i=>{
        const until=i.expires*1000-Date.now();
        return until>3600000?[until-3600000,until]:[until];
      });
      if(times.length)timer=window.setTimeout(()=>setRefresh(n=>n+1),Math.max(1000,Math.min(...times)+500));
    }).catch(reason=>{
      if(current){setData(undefined);setError(explain(reason));}
    }).finally(()=>{if(current)setBusy(false);});
    return ()=>{current=false;window.clearTimeout(timer);};
  },[refresh]);

  async function run(task:()=>Promise<void>,success:string){
    if(busy)return;
    setBusy(true);setError("");setNotice("");
    try{await task();setNotice(success);setForm(false);}
    catch(reason){setError(explain(reason));}
    finally{setRefresh(n=>n+1);}
  }

  function invite(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    const fields=new FormData(e.currentTarget);
    const version_ids=fields.getAll("version");
    if(!version_ids.length||version_ids.length>10){setError("Select 1 to 10 ready versions.");return;}
    run(()=>change("invitations",{login:fields.get("login"),minutes:Number(fields.get("minutes")),
      alerts:fields.has("alerts"),version_ids}),"Invitation submitted for an eligible account.");
  }

  function accept(e:FormEvent<HTMLFormElement>,id:string){
    e.preventDefault();
    const password=new FormData(e.currentTarget).get("password");
    e.currentTarget.reset();
    run(()=>change(id+"/accept",{password}),"Invitation accepted.");
  }

  function card(item:Relationship){
    const pending=item.status==="pending";
    return <article className="family-card" key={item.id}>
      <div className="panel-head"><strong>{item.login}</strong>
        <span className="grant-state">{item.status}</span></div>
      <p className="note">Read only &middot; {new Date(item.expires*1000).toLocaleString("en-IN")} deadline</p>
      {item.alert&&<p className="saved" role="status">{item.alert}</p>}
      {item.versions.map(v=><div className="contact-row" key={v.id}>
        <div><strong>{v.title}</strong><p>{v.category} &middot; {v.occurred_on} &middot; Version {v.number}</p></div>
        {!item.owner&&<button onClick={()=>run(()=>download(item.id,v),"Family download started.")}>Download version</button>}
      </div>)}
      {item.status==="active"&&!item.versions.length&&<p>No shared versions are available.</p>}
      {item.owner&&live(item)&&<>
        <small>In-app alerts {item.alerts?"allowed":"off"}</small>
        <div className="form-buttons"><button className="withdraw" onClick={()=>{
          if(window.confirm("End this invitation and all access it grants? Previous downloads cannot be recalled."))
            run(()=>change(item.id+"/revoke"),"Family access revoked.");
        }}>{pending?"Cancel invitation":"Revoke family access"}</button></div>
      </>}
      {!item.owner&&pending&&<form method="post" onSubmit={e=>accept(e,item.id)}>
        <label>Confirm your account password<input name="password" required type="password"
          autoComplete="current-password" minLength={15} maxLength={128}/></label>
        <div className="form-buttons">
          <button className="primary">Accept invitation</button>
          <button type="button" onClick={()=>run(()=>change(item.id+"/decline"),"Invitation declined.")}>Decline</button>
        </div>
      </form>}
      {item.muted!==undefined&&<button onClick={()=>run(()=>change(item.id+"/settings",{muted:!item.muted}),
        "Alert preference saved.")}>{item.muted?"Enable alerts":"Mute alerts"}</button>}
    </article>;
  }

  const sent=data?.items.filter(i=>i.owner&&live(i))??[];
  const received=data?.items.filter(i=>!i.owner)??[];
  return <section className="panel family">
    <div className="panel-head"><h2>{activity?"Family activity":form?"Invite a caregiver":"Trusted caregivers"}</h2>
      <button disabled={busy} onClick={()=>{setError("");setNotice("");setBusy(true);setRefresh(n=>n+1);}}>Refresh family</button></div>
    {error&&<p role="alert" className="error">{error}</p>}
    {notice&&<p role="status" className="saved">{notice}</p>}
    {!data&&!error&&<p role="status">Loading family access...</p>}
    {data&&<fieldset disabled={busy}>
      {activity||form?<button onClick={()=>{setActivity(false);setForm(false);setError("");}}>Back to family</button>:null}
      {activity?<>
        <p className="note">Latest 50 events for your invitations</p>
        {!data.activity.length&&<p>No family activity yet.</p>}
        {data.activity.map(e=><div className="contact-row" key={e.id}>
          <div><strong>{e.login}</strong><p>{e.event}{e.title?" / "+e.title+" v"+e.number:""}</p></div>
          <small>{new Date(e.created_at).toLocaleString("en-IN")}</small>
        </div>)}
      </>:form?<form method="post" onSubmit={invite}>
        <p className="note">Use a registered synthetic account. Check the address carefully. No email is sent.</p>
        <label>Caregiver email<input type="email" name="login" required placeholder="family@example.invalid"/></label>
        <label>Minutes from invitation<input type="number" name="minutes" min={1} max={1440} required defaultValue={60}/></label>
        <h3>Share ready versions</h3>
        <p className="note">Select up to ten. Later versions stay private.</p>
        {!data.choices.length&&<p>Upload a synthetic document in Vault and wait for Ready.</p>}
        {data.choices.map(v=><label className="toggle" key={v.id}>
          <input type="checkbox" name="version" value={v.id}/>
          <span>{v.title} &middot; {v.occurred_on} &middot; Version {v.number}</span></label>)}
        <label className="toggle"><input type="checkbox" name="alerts"/>Allow availability and expiry alerts in Family</label>
        <p className="note">Recipients can download selected files. A saved copy cannot be recalled.</p>
        <button className="primary" disabled={!data.choices.length}>Send invitation</button>
      </form>:<>
        <p className="note">{sent.length} of 2 places used. Pending invitations count toward the limit.</p>
        {sent.map(card)}
        <div className="form-buttons">
          <button className="primary" disabled={sent.length>=2} onClick={()=>{setForm(true);setNotice("");}}>Invite caregiver</button>
          <button onClick={()=>{setActivity(true);setNotice("");}}>Family activity</button>
        </div>
        <h3>Shared with me</h3>
        {!received.length&&<p className="note">No invitations yet. Emergency contacts receive no automatic access.</p>}
        {received.map(card)}
        {data.items.some(i=>i.owner&&!live(i))&&<details><summary>Previous invitations</summary>
          {data.items.filter(i=>i.owner&&!live(i)).map(card)}</details>}
      </>}
    </fieldset>}
  </section>;
}
