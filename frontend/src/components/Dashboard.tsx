"use client";

import {ServiceRequests} from "./Operations";
import Billing from "./Billing";

import Insurance from "./Insurance";
import Family from "./Family";
import Organizations from "./Organizations";
import Vault from "./Vault";
import {useCallback,useEffect,useState,type ReactNode,type FormEvent} from "react";
import {AuthError} from "@/services/auth";
import {profile,timeline,type Contact,type Entry,type Profile} from "@/services/patients";
import {Brand} from "./Site";
import "./dashboard.css";

const views = ["Overview","Vault","Profile","Contacts","Timeline","Teams","Family","Insurance","Settings"] as const;
type View = typeof views[number];
const paths = {
  Overview:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  Insurance:"M12 3L3 7v5q0 6 9 10 9-4 9-10V7z M8 12l3 3 5-6",
  Family:"M3 20v-2a5 5 0 0 1 5-5h2a5 5 0 0 1 5 5v2M9 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M16 4a3 3 0 0 1 0 6M17 13a5 5 0 0 1 4 5v2",
  Teams:"M4 21V4h16v17M2 21h20M9 21v-6h6v6M9 8h6M12 5v6",
  Vault:"M3 7V4h7l2 3h9v13H3z M3 10h18 M12 12v6 M9 15h6",
  Profile:"M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M4 21v-1a8 6 0 0 1 16 0v1",
  Contacts:"M13 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M2 21v-1a7 5 0 0 1 14 0v1M16 4a4 4 0 0 1 0 8M18 15q4 1 4 6",
  Timeline:"M4 6a10 10 0 1 1-1 10M3 2v6h6M12 7v6l4 2",
  Settings:"M3 6h4m4 0h10M3 18h10m4 0h4M11 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
};
function Icon({name}:{name:View}){
  return <svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>;
}

function format(value:string|null,p:Profile){
  if(!value)return "Not set";
  return new Date(value+"T12:00:00Z").toLocaleDateString("en-IN",{
    dateStyle:p.date_style==="long"?"medium":"short",timeZone:"UTC"});
}

function warning(reason:unknown) {
  const status=reason instanceof AuthError ? reason.status : 0;
  if(status===401) window.location.replace("/login");
  if(status===412 || status===404) return "Your information changed. Reload this page before editing.";
  if(status===409) return "Check for a duplicate email or the five-contact limit.";
  if(status===422) return "Check your entries. Use only fictional details and an .invalid email.";
  if(status===429) return "Too many changes. Wait one minute and try again.";
  return "Could not verify your data. Check the connection and reload.";
}

export default function Dashboard({signOut}:{signOut:ReactNode}){
  const [view,setView]=useState<View>("Overview");
  const [patient,setPatient]=useState<Profile|null>(null);
  const [entries,setEntries]=useState<Entry[]>([]);
  const [reveal,setReveal]=useState(false);
  const [message,setMessage]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [edit,setEdit]=useState<Contact|"new"|null>(null);

  useEffect(()=>{
    let current=true;
    async function load(){
      const p=await profile();
      const rows=await timeline(p.patient_id);
      if(current){setPatient(p);setEntries(rows);}
    }
    load().catch(e=>{if(current)setError(warning(e));});
    return ()=>{current=false;};
  },[]);

  const reloadTimeline=useCallback(()=>{
    if(patient)timeline(patient.patient_id).then(setEntries).catch(reason=>setError(warning(reason)));
  },[patient]);

  function move(next:View){
    if(next==="Timeline"||next==="Overview")reloadTimeline();
    setView(next);setError("");setMessage("");setEdit(null);setReveal(false);
    window.scrollTo(0,0);
  }

  async function save(path:string,method:string,body?:object){
    if(!patient||busy)return;
    setBusy(true);setMessage("");setError("");
    try {
      const updated=await profile(path,method,body,patient.version);
      if(updated.patient_id!==patient.patient_id) throw new AuthError(412);
      setPatient(updated);setEdit(null);setReveal(false);
      setMessage(method==="DELETE"?"Contact removed.":"Changes saved.");
    }catch(reason){setError(warning(reason));}
    finally{setBusy(false);}
  }

  function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    const fields=new FormData(e.currentTarget);
    const get=(key:string)=>String(fields.get(key)??"").trim();
    if(view==="Contacts"&&edit){
      const add=edit==="new";
      return save(add?"/contacts":"/contacts/"+edit.id,add?"POST":"PATCH",
        {name:get("name"),relationship:get("relationship"),email:get("email")});
    }
    if(view==="Settings")return save("","PATCH",{mask_id:fields.has("mask_id"),date_style:get("date_style")});
    return save("","PATCH",{display_name:get("display_name"),city:get("city"),birth_date:get("birth_date")||null});
  }

  const p=patient;
  const contact=edit==="new"?null:edit;
  const overview=view==="Overview";
  const action=<button className="primary" disabled={busy}>{busy?"Saving…":"Save changes"}</button>;
  return <div className="workspace">
    <div className="rail"><Brand/>
      <nav aria-label="Patient workspace">{views.map(name=>
        <button key={name} disabled={busy||!p} aria-current={view===name?"page":undefined}
          onClick={()=>move(name)}><Icon name={name}/>{name}</button>)}</nav>
      <div className="rail-end">{signOut}</div>
    </div>
    <main className="desk">
      <div className="desk-title"><div><div className="eyebrow">Patient workspace</div>
        <h1>{overview?"My dashboard":view==="Contacts"?"Emergency contacts":view}</h1></div>
        <span className="badge">Synthetic data only</span>
      </div>
      {error&&<div role="alert" className="error">{error} <button onClick={()=>window.location.reload()}>Reload</button></div>}
      {message&&<p role="status" className="saved">{message}</p>}
      {!p&&!error&&<p role="status">Loading your workspace…</p>}
      {p&&<div className={overview?"dashboard-grid":"single-panel"}>
        {view==="Insurance"&&<Insurance patient={p}/>}
        {view==="Family"&&<Family/>}
        {view==="Teams"&&<Organizations/>}
        {view==="Vault"&&<Vault version={p.version} refreshTimeline={reloadTimeline}/>}
        {overview&&<>
          <section className="idcard">
            <svg className="pulse" viewBox="0 0 260 160" aria-hidden="true">
              <circle cx="181" cy="70" r="65"/><circle cx="181" cy="70" r="89"/><circle cx="181" cy="70" r="114"/>
              <path d="M20 80h78l14-22 17 43 24-78 23 105 15-48h70" strokeWidth="3"/>
            </svg>
            <div className="id-label">MediVault · Patient ID</div>
            <h2>{p.display_name||"My patient card"}</h2>
            <code>{p.mask_id&&!reveal?"•••• •••• •••• "+p.patient_id.slice(-4):p.patient_id}</code>
            {p.mask_id&&<button onClick={()=>setReveal(!reveal)}>{reveal?"Hide ID":"Show ID"}</button>}
          </section>
          <section className="panel">
            <div className="panel-head"><h2>Profile</h2><button onClick={()=>move("Profile")}>Edit profile</button></div>
            <dl>{[["Display name",p.display_name],["Date of birth",format(p.birth_date,p)],["City",p.city]].map(([label,value])=>
              <div key={label}><dt>{label}</dt><dd>{value||"Not set"}</dd></div>)}</dl>
          </section>
        </>}
        {(overview||view==="Timeline")&&<section className="panel">
          <div className="panel-head"><h2>Medical timeline</h2><button onClick={()=>move("Vault")}>Open vault</button>
            {overview&&<button onClick={()=>move("Timeline")}>View timeline</button>}</div>
          {entries.length===0?<div className="empty"><Icon name="Timeline"/><h3>No records yet</h3>
            <p>Add a synthetic document to the vault to start your timeline.</p></div>:
            <ul>{entries.map(row=><li key={row.id} className="contact-row"><span>{row.title}</span><small>{format(row.occurred_on,p)}</small></li>)}</ul>}
        </section>}
        {(overview||view==="Contacts")&&<section className="panel">
          <div className="panel-head"><h2>{overview?"Emergency contacts":edit?(contact?"Edit contact":"New contact"):"Saved contacts"}</h2>
            {overview&&<button onClick={()=>move("Contacts")}>Manage</button>}</div>
          {edit?<form method="post" onSubmit={submit}>
            <label>Contact name<input required name="name" maxLength={80} defaultValue={contact?.name}/></label>
            <label>Relationship<input required name="relationship" maxLength={40} defaultValue={contact?.relationship}/></label>
            <label>Test email<input type="email" required name="email" maxLength={254} pattern=".+[.]invalid" placeholder="friend@example.invalid" defaultValue={contact?.email}/></label>
            <div className="form-buttons">{action}<button type="button" disabled={busy} onClick={()=>setEdit(null)}>Cancel</button></div>
          </form>:<>
            {p.contacts.length===0?<div className="empty"><Icon name="Contacts"/><h3>No contacts added</h3>
              <p>Save up to five fictional contacts for your account.</p></div>:
              p.contacts.map(c=><div className="contact-row" key={c.id}>
                <div><strong>{c.name}</strong><p>{c.relationship}</p>{!overview&&<p>{c.email}</p>}</div>
                {!overview&&<div><button disabled={busy} onClick={()=>{setEdit(c);setMessage("");setError("");}}>Edit</button>
                  <button className="remove" disabled={busy} onClick={()=>{
                    if(window.confirm("Remove this contact from your list?")) save("/contacts/"+c.id,"DELETE");
                  }}>Remove</button></div>}
              </div>)}
            {!overview&&p.contacts.length<5&&<button className="primary" disabled={busy} onClick={()=>{setEdit("new");setMessage("");setError("");}}>Add contact</button>}
          </>}
          {!overview&&<p className="note">Contacts receive no messages or access to your records. Removed contacts are archived.</p>}
        </section>}
        {view==="Profile"&&<section className="panel">
          <h2>Personal details</h2><p className="note">Enter fictional information only. All fields are optional.</p>
          <form method="post" onSubmit={submit} key={p.version}>
            <label>Display name<input name="display_name" maxLength={80} defaultValue={p.display_name}/></label>
            <label>Date of birth<input type="date" name="birth_date" max={new Date().toISOString().slice(0,10)} defaultValue={p.birth_date??""}/></label>
            <label>City<input name="city" maxLength={80} defaultValue={p.city}/></label>
            {action}
          </form>
        </section>}
        {view==="Settings"&&<section className="panel">
          <h2>Dashboard preferences</h2>
          <form method="post" onSubmit={submit}>
            <label className="toggle"><input type="checkbox" name="mask_id" defaultChecked={p.mask_id}/>Hide my full patient ID by default</label>
            <label>Date format<select name="date_style" defaultValue={p.date_style}>
              <option value="long">Written month · 12 Jan 2000</option>
              <option value="short">Numeric · 12/01/00</option>
            </select></label>
            {action}
          </form>
        </section>}
        {view==="Settings"&&<ServiceRequests key={"cases"+p.version} patient={p}/>}
        {view==="Settings"&&<Billing key={p.version} patient={p}/>}
      </div>}
    </main>
  </div>;
}
