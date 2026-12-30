"use client";

import {Operations} from "./Operations";
import Billing from "./Billing";

import {useEffect,useState,type FormEvent} from "react";
import Sharing from "./Sharing";
import Emergency from "./Emergency";
import {AuthError} from "@/services/auth";
import {hospital,passkey,type Match,type Member,type Overview,type Person} from "@/services/hospitals";

function values(event:FormEvent<HTMLFormElement>){
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget));
}

function explain(error:unknown){
  if(error instanceof AuthError){
    if(error.status===401)window.location.replace("/login");
    if(error.status===403)return "Access denied. Check membership and verify your passkey again.";
    if(error.status===422)return "Check the entered details and use synthetic .invalid addresses.";
    if(error.status===429)return "Too many attempts. Try again in a minute.";
    if([404,409].includes(error.status))return "This request is no longer available. Refresh to continue.";
  }
  if(error instanceof DOMException && error.name==="NotAllowedError")return "Passkey check cancelled or unavailable.";
  return "Could not finish this action. Check the service and your browser's passkey support.";
}

export default function Organizations(){
  const [overview,setOverview]=useState<Overview>();
  const [member,setMember]=useState<Member>();
  const [team,setTeam]=useState<Person[]>([]);
  const [matches,setMatches]=useState<Match[]>([]);
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState("");
  const [error,setError]=useState("");

  useEffect(()=>{
    let live=true;
    hospital<Overview>().then(data=>{if(live)setOverview(data);})
      .catch(reason=>{if(live)setError(explain(reason));});
    return ()=>{live=false;};
  },[]);
  useEffect(()=>{
    if(!member)return;
    const timer=setTimeout(()=>{setMember(undefined);setTeam([]);setMatches([]);},300000);
    return ()=>clearTimeout(timer);
  },[member]);

  async function run(task:()=>Promise<string>){
    if(busy)return;
    setBusy(true);setNotice("");setError("");
    try{setNotice(await task());}
    catch(reason){setMember(undefined);setTeam([]);setMatches([]);setError(explain(reason));}
    finally{setBusy(false);}
  }

  async function reload(current?:Member){
    if(current?.role==="Admin"){
      setTeam((await hospital<{items:Person[]}>(current.hospital+"/team")).items);
    }else if(current && current.role!=="Nurse"){
      setMatches((await hospital<{items:Match[]}>(current.hospital+"/matches")).items);
    }else{
      setOverview(await hospital<Overview>());
    }
    setMember(current);
  }

  function submit(path:string,body:object,message:string){
    run(async()=>{await hospital(path,body);await reload(member);return message;});
  }

  function unlock(item:Member){
    run(async()=>{
      const result=await passkey(item.hospital);
      await reload(result.state==="unlocked"?item:undefined);
      return result.state==="unlocked"?"Passkey verified for five minutes.":"Passkey enrolled. Operator review is required.";
    });
  }

  return <section className="panel organizations">
    <div className="panel-head">
      <h2>{member?member.name:"Organizations"}</h2>
      <button disabled={busy} onClick={()=>run(async()=>{await reload(member);return "";})}>Refresh</button>
    </div>
    <p className="note">Local simulation &middot; Synthetic accounts only. Matching gives no record access.</p>
    {error&&<p role="alert" className="error">{error}</p>}
    {notice&&<p role="status" className="saved">{notice}</p>}
    <fieldset disabled={busy}>
    {!overview&&!error&&<p>Loading organizations...</p>}
    {overview&&!member&&<>
      {overview.requests.length>0&&<><h3>Confirm your visit</h3>
        <p className="note">Confirm only if you recognize the organization and requested this match.</p>
        {overview.requests.map(r=><div key={r.id} className="contact-row">
          <strong>{r.name} &middot; {r.role}</strong>
          <div>{[true,false].map(confirm=><button key={String(confirm)} onClick={()=>
            submit("matches/"+r.id+"/decision",{confirm},confirm?"Match confirmed. No records shared.":"Request declined.")}>
            {confirm?"Confirm match":"Decline"}</button>)}</div>
        </div>)}</>}
      <Sharing/>
      {overview.memberships.length>0&&<h3>My organizations</h3>}
      {overview.memberships.map(m=><div key={m.id} className="contact-row">
        <div><strong>{m.name}</strong><p>{m.kind} &middot; {m.role}</p></div>
        {m.status==="invited"?<button onClick={()=>submit(m.hospital+"/accept",{},"Invitation accepted.")}>Accept invitation</button>:
          m.approved===false?<p>Review declined</p>:
          m.role!=="Admin"&&!m.verified?<p>Organization unavailable</p>:
          !m.factor?<button onClick={()=>unlock(m)}>Enroll passkey</button>:
          !m.approved?<div className="review"><strong>Awaiting operator review</strong>
            <p>Membership <code data-testid="member">{m.id}</code></p><p>Key reference <code>{m.factor}</code></p></div>:
          <button onClick={()=>unlock(m)}>Unlock with passkey</button>}
      </div>)}
      <form method="post" onSubmit={e=>submit("",values(e),"Application submitted. Enroll a passkey to continue.")}>
        <h3>Register an organization</h3>
        <label>Organization name<input name="name" minLength={2} maxLength={100} required placeholder="Synthetic Care Centre"/></label>
        <label>Organization type<select name="kind"><option>Clinic</option><option>Hospital</option></select></label>
        <button className="primary">Submit application</button>
      </form>
    </>}
    {member&&<>
      <div className="contact-row"><strong>{member.role}</strong>
        <button onClick={()=>run(async()=>{await reload();return "";})}>All organizations</button></div>
      {(member.role==="Admin"||member.role==="Doctor")&&<Emergency key={member.id} member={member}/>}
      {member.role==="Admin"?<>
        {member.operator&&<Operations key={"ops"+member.id}/>}
        <Billing key={member.id} hospital={member.hospital}/>
        <h3>Staff</h3>
        {team.length===0&&<p className="note">No invitations yet.</p>}
        {team.map(p=><div className="contact-row" key={p.id}>
          <div><strong>{p.login}</strong><p>{p.role} &middot; {p.status}</p></div>
          {p.status!=="inactive"&&<button onClick={()=>{
            if(window.confirm("Deactivate this membership immediately?"))
              submit(member.hospital+"/deactivate/"+p.id,{},"Membership deactivated.");
          }}>Deactivate</button>}
        </div>)}
        <form method="post" onSubmit={e=>submit(member.hospital+"/invitations",values(e),"Invitation submitted for an eligible registered account.")}>
          <label>Registered test email<input required type="email" name="login" placeholder="staff@example.invalid"/></label>
          <label>Staff role<select name="role"><option>Doctor</option><option>Receptionist</option><option>Nurse</option></select></label>
          <p className="note">In-app invitations expire in 24 hours. No email is sent.</p>
          <button className="primary">Invite staff</button>
        </form>
      </>:member.role==="Nurse"?<p className="note">No assigned duties. Patient lookup and record access are unavailable.</p>:<>
        <form method="post" onSubmit={e=>submit(member.hospital+"/lookup",values(e),"Match requested. Refresh after patient confirmation.")}>
          <label>Exact patient ID<input name="patient_id" required maxLength={36}/></label>
          <p className="note">The patient has ten minutes to confirm in Teams.</p>
          <button className="primary">Request match</button>
        </form>
        {matches.map(m=><div className="contact-row" key={m.id}>
          <div><strong>Request {m.id.slice(0,8)}</strong><p>{m.confirmed?"Confirmed":"Pending"}</p></div>
          {m.category?<p>{m.category} &middot; Draft prepared</p>:m.confirmed&&member.role==="Doctor"&&
            <form method="post" onSubmit={e=>submit(member.hospital+"/drafts",{...values(e),match_id:m.id},"Draft prepared. Review encounter permissions below.")}>
              <label>Document category<select name="category">{["Lab report","Prescription","Radiology","Discharge summary","Bill","Insurance"].map(v=><option key={v}>{v}</option>)}</select></label>
              <button className="primary">Prepare encounter</button>
            </form>}
        </div>)}
        {member.role==="Doctor"&&<Sharing hospital={member.hospital} matches={matches}/>}
      </>}
    </>}
    </fieldset>
  </section>;
}
