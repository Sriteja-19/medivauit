"use client";

import {useEffect,useState,type FormEvent} from "react";
import type {Profile} from "@/services/patients";
import {AuthError} from "@/services/auth";
import {loadOrganizer,saveChange,type Organizer,type Change} from "@/services/insurance";

const base="insurance/policies";
const choices={unset:"No preference",interested:"Interested",decline:"Not interested"};

function explain(reason:unknown){
  const code=reason instanceof AuthError?reason.status:0;
  if(code===401)window.location.replace("/login");
  if(code===409)return "Duplicate reference or another edit was saved. Refresh and check.";
  if(code===422)return "Check the date, fictional name and DEMO- reference. Check the displayed document limit for your claim.";
  if(code===404||code===412)return "Access or saved details changed. Reload this page.";
  return "Could not confirm the result. Refresh before trying again.";
}

function Reference({name}:{name:string}){
  return <label>{name}<input name="reference" required pattern="DEMO-[A-Z0-9\x2d]{1,27}"
    placeholder="DEMO-100" maxLength={32} autoComplete="off"/></label>;
}

function Expiry({policy}:{policy?:Organizer["policies"][number]}){
  return <>
    <label>Expiry date<input type="date" required name="expires" defaultValue={policy?.expires}/></label>
    <label className="toggle"><input type="checkbox" name="reminders" defaultChecked={policy?.reminders}/>
      Preview reminders within 30 days of expiry</label>
  </>;
}

export default function Insurance({patient}:{patient:Profile}){
  const [data,setData]=useState<Organizer|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [note,setNote]=useState("");

  useEffect(()=>{
    let active=true;
    loadOrganizer(patient).then(value=>{if(active)setData(value);})
      .catch(reason=>{if(active)setError(explain(reason));});
    return ()=>{active=false;};
  },[patient]);

  async function update(change?:Change,form?:HTMLFormElement){
    if(busy)return;
    setBusy(true);setError("");setNote("");
    try{
      if(change)await saveChange(patient,change);
      const fresh=await loadOrganizer(patient);
      setData(fresh);
      if(change?.method==="POST")form?.reset();
      setNote(change?"Saved privately. Nothing was sent.":"Updated from saved details.");
    }catch(reason){
      setError(explain(reason));
      if(reason instanceof AuthError&&[401,403,404,412].includes(reason.status))setData(null);
    }finally{setBusy(false);}
  }

  function submit(event:FormEvent<HTMLFormElement>,path:string,revision?:number){
    event.preventDefault();
    const form=event.currentTarget;
    const fields=new FormData(form);
    const body:Record<string,unknown>=Object.fromEntries(fields);
    if(fields.has("expires"))body.reminders=fields.has("reminders");
    if(path.endsWith("/claims"))body.documents=fields.getAll("documents");
    if(revision!==undefined)body.revision=revision;
    void update({path,method:revision===undefined?"POST":"PATCH",body},form);
  }

  return <div className="organizer">
    <section className="panel">
      <div className="panel-head"><h2>Renewal reminders</h2>
        <button disabled={busy} onClick={()=>void update()}>Refresh</button></div>
      <p className="note">Development preview only. No messages are sent. Dates use India time.</p>
      {error&&<p role="alert" className="error">{error}</p>}
      {(busy||note||(!data&&!error))&&<p role="status">{busy||!data?"Checking saved details...":note}</p>}
      {data&&<><p className="note">As of {data.notices.as_of}</p>
        {!data.notices.items.length&&<p>No reminders due.</p>}
        {data.notices.items.map(n=><div key={n.policy} className="renewal">
          <strong>{data.policies.find(p=>p.id===n.policy)?.reference}</strong>
          <p>{n.preview}</p></div>)}</>}
    </section>
    {data&&<>
      <section className="panel">
        <h2>Policies and claims</h2>
        <p className="note">Use fictional details and references starting with DEMO-. Claim checklists stay here. Nothing is filed with an insurer.</p>
        <details className="policy-add"><summary>Add a policy</summary>
          <form onSubmit={e=>submit(e,base)}><fieldset disabled={busy}>
            <label>Fictional insurer<input required name="insurer" minLength={2} maxLength={60} placeholder="Demo Mutual"/></label>
            <Reference name="Policy reference"/><Expiry/>
            <button className="primary">Save policy</button>
          </fieldset></form>
        </details>
        {data.policies.map(p=><article key={p.id}>
          <div className="panel-head"><h3>{p.insurer} &middot; {p.reference}</h3>
            <span className="badge">{p.expires<data.notices.as_of?"Expired":"Expires"} {p.expires}</span></div>
          <details><summary>Manage expiry and reminders</summary>
            <form key={p.revision} onSubmit={e=>submit(e,base+"/"+p.id,p.revision)}>
              <fieldset disabled={busy}><Expiry policy={p}/><button className="primary">Update policy</button></fieldset>
            </form>
          </details>
          {data.claims.filter(c=>c.policy===p.id).map(c=><div className="claim" key={c.id}>
            <strong>Claim {c.reference}</strong>
            {c.documents.map((doc,i)=><p key={i}>{doc?doc.title+" / Version "+doc.number:"Document unavailable"}</p>)}
            <form key={c.revision} onSubmit={e=>submit(e,"insurance/claims/"+c.id,c.revision)}>
              <fieldset disabled={busy}><label>Local checklist stage<select name="stage" defaultValue={c.stage}>
                <option value="preparing">Preparing</option><option value="review">Ready for review</option>
                <option value="closed">Closed</option></select></label>
                <button className="primary">Save stage</button></fieldset>
            </form>
          </div>)}
          <details><summary>New claim checklist</summary>
            {!data.documents.length?<p>Upload a document in Vault and wait for scanning to finish.</p>:
              <form onSubmit={e=>submit(e,base+"/"+p.id+"/claims")}><fieldset disabled={busy}>
                <Reference name="Claim reference"/>
                <p>Select 1 to {data.claim_limit} ready Vault documents. Links stay on these versions.</p>
                {data.documents.map(d=><label key={d.id} className="toggle">
                  <input type="checkbox" name="documents" value={d.id}/>{d.title} / {d.category} / Version {d.number}</label>)}
                <button className="primary">Save checklist</button>
              </fieldset></form>}
          </details>
        </article>)}
      </section>
      <section className="panel">
        <h2>Organ donation preference</h2>
        <p>Private reminder only. This does not register you as a donor or give consent for donation.</p>
        <p className="note">Choose No preference to clear your current choice. Earlier revisions remain in local history.</p>
        <form key={data.donation.revision} onSubmit={e=>submit(e,"donation-preference",data.donation.revision)}>
          <fieldset disabled={busy}><label>Private preference<select name="preference" defaultValue={data.donation.preference}>
            {Object.entries(choices).map(([value,label])=><option key={value} value={value}>{label}</option>)}
          </select></label><button className="primary">Save preference</button></fieldset>
        </form>
      </section>
    </>}
  </div>;
}
