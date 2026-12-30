"use client";

import {useEffect, useState} from "react";
import {AuthError} from "@/services/auth";
import {hospital, type Member} from "@/services/hospitals";

type Grant = {id:string; decision:string; expires:number|null; notice:boolean};
type Entry = Grant & {
  scenario:string; reason:string; matched:boolean; created:number; closed:boolean;
  outcome:string|null; opened:string|null; member:string; policy:string;
};

const scenarios = {
  arrival:"Arrival with an approved contact", private:"No contact permission",
  duplicate_phone:"Ambiguous phone match", consent:"Existing consent covers the action",
  refusal:"Patient refusal", revoked:"Permission revoked", unknown:"Policy unavailable", disabled:"Simulation disabled",
  audit_outage:"Audit outage", clock_outage:"Expiry service outage",
};

const when = (seconds:number) => new Date(seconds*1000).toLocaleString();
const display = (value:string) => value.replaceAll("_"," ");

export default function Emergency({member}:{member:Member}) {
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState("");
  const [grant,setGrant]=useState<Grant|null>(null);
  const [entries,setEntries]=useState<Entry[]|null>(null);
  const scope={hospital:member.hospital};

  useEffect(()=>{
    if(!grant?.expires)return;
    const timer=setTimeout(()=>{
      setGrant(null);
      setMessage("Drill expired. No further reads are available.");
    },Math.max(0,grant.expires*1000-Date.now()));
    return ()=>clearTimeout(timer);
  },[grant]);

  async function run(action:()=>Promise<void>){
    setBusy(true);
    setMessage("");
    setGrant(null);
    setEntries(null);
    try {await action();}
    catch(error){
      const code=error instanceof AuthError?error.status:0;
      setMessage(code===429?"Attempt limit reached. Wait a minute.":
        code===403?"Drill denied. Check the scenario, membership and passkey.":
        code===409?"Already processed. Refresh the review list.":
        "Drill unavailable. No summary released.");
    } finally {setBusy(false);}
  }

  async function history(){
    const result=await hospital<{items:Entry[]}>("history/"+member.hospital,undefined,"emergency");
    setEntries(result.items);
  }

  return <details className="drill">
    <summary>Emergency simulation</summary>
    <p className="note">Training only · Fictional cases and mock notices. No messages are sent.
      Continue hospital procedures independently, including during denials or outages.</p>
    {member.role==="Doctor"?<>
      <form onSubmit={event=>{
        event.preventDefault();
        const fields=Object.fromEntries(new FormData(event.currentTarget));
        void run(async()=>{
          const result=await hospital<Grant>("requests",{...scope,...fields,attempt:crypto.randomUUID()},"emergency");
          if(result.decision==="normal_consent"){
            setMessage("Use normal consent. No exception issued.");
          }else setGrant(result);
        });
      }}>
        <label>Training scenario<select name="scenario">
          {Object.entries(scenarios).map(([key,label])=><option key={key} value={key}>{label}</option>)}
        </select></label>
        <label>Drill reason<select name="reason" defaultValue="unspecified">
          <option value="unspecified">Select reason</option>
          <option value="unresponsive">Unresponsive arrival</option>
          <option value="routine">Routine visit</option>
        </select></label>
        <label>Training wristband<input name="proof" required maxLength={16} autoComplete="off" placeholder="Use BAND-42 for case 42"/></label>
        <button disabled={busy}>Run drill</button>
      </form>
      {grant?.expires&&<div className="note">
        <p>One read until {when(grant.expires)}.</p>
        <p>{grant.notice?"Mock notice for Contact A · A training exception was opened.":"No contact notice permitted."}</p>
        <button disabled={busy} onClick={()=>void run(async()=>{
          const result=await hospital<{summary:string}>("requests/"+grant.id+"/read",scope,"emergency");
          setMessage(result.summary+" · Session closed.");
        })}>Read training summary</button>
      </div>}
    </>:<>
      <button disabled={busy} onClick={()=>void run(history)}>Refresh drill reviews</button>
      {entries?.length===0&&<p>No drills recorded.</p>}
      {entries?.map(item=><article key={item.id} className="contact-row">
        <div><strong>{display(item.scenario)} · {display(item.decision)}</strong>
          <p>{when(item.created)} · {item.policy} · Staff {item.member.slice(0,8)}</p>
          <p>{display(item.reason)} · {item.matched?"Matched":"Uncertain"} · {item.notice?"Mock notice logged":"No notice"}</p>
          <p>{item.opened?"Read once":item.closed?"Closed without a read":"Awaiting read or expiry"}</p>
        </div>
        {item.outcome?<strong>Review {item.outcome}</strong>:item.closed&&
          <div>{["accepted","escalated"].map(outcome=>
            <button key={outcome} disabled={busy} onClick={()=>void run(async()=>{
              await hospital("requests/"+item.id+"/reviews",{...scope,outcome},"emergency");
              await history();
            })}>{outcome==="accepted"?"Accept review":"Escalate drill"}</button>)}</div>}
      </article>)}
    </>}
    {message&&<p role="status">{message}</p>}
  </details>;
}
