"use client";

import {useEffect,useState,type FormEvent} from "react";
import {AuthError} from "@/services/auth";
import {list,history,save,download,type History,type Share} from "@/services/consent";
import type {Match} from "@/services/hospitals";

const purpose=(s:string)=>s==="follow_up"?"Follow-up":"Encounter review";
const date=(t:number)=>new Date(t*1000).toLocaleString("en-IN");
function fields(e:FormEvent<HTMLFormElement>){
  e.preventDefault();
  return new FormData(e.currentTarget);
}
function message(e:unknown){
  if(e instanceof AuthError){
    if(e.status===401)window.location.replace("/login");
    if(e.status===403||e.status===404)return "Access denied. Refresh requests or verify your passkey again.";
    if(e.status===409)return "This request changed or the file is a duplicate. Refresh requests.";
    if([413,415,422].includes(e.status))return "Check the file, category and duration.";
    if(e.status===429)return "Too many attempts. Please retry in one minute.";
  }
  return "Could not verify access. Refresh requests to try again.";
}

export default function Sharing({hospital,matches=[]}:{hospital?:string;matches?:Match[]}){
  const [items,setItems]=useState<Share[]>([]);
  const [events,setEvents]=useState<History>();
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [refresh,setRefresh]=useState(0);

  useEffect(()=>{
    let live=true;
    const load=()=>list(hospital).then(data=>{
      if(live){setItems(data);setLoading(false);}
    }).catch(e=>{if(live){setError(message(e));setItems([]);setLoading(false);}});
    load();
    return ()=>{live=false;};
  },[hospital,refresh]);

  async function run(task:()=>Promise<void>,success:string){
    if(loading)return;
    setLoading(true);setError("");setNotice("");
    try{
      await task();
      setEvents(undefined);setNotice(success);
    }catch(e){setError(message(e));}
    finally{setRefresh(n=>n+1);}
  }

  function submit(path:string,body:object,success:string){
    run(()=>save(path,body),success);
  }

  async function showHistory(cursor?:string){
    setLoading(true);setError("");setNotice("");
    try{setEvents(await history(cursor));}
    catch(e){setError(message(e));}
    finally{setLoading(false);}
  }

  return <fieldset className="sharing" disabled={loading}>
    <div className="panel-head">
      <h3>{hospital?"Encounter permissions":"My record sharing"}</h3>
      <button type="button" onClick={()=>run(async()=>{},"")}>Refresh requests</button>
    </div>
    {error&&<p role="alert" className="error">{error}</p>}
    {notice&&<p role="status" className="saved">{notice}</p>}
    {!hospital&&<button type="button" onClick={()=>events?setEvents(undefined):showHistory()}>
      {events?"Back to permissions":"Access history"}</button>}
    {loading&&<p role="status">Checking permissions...</p>}
    {events?<div>
      {!events.items.length&&<p className="note">No sharing activity.</p>}
      {events.items.map(e=><div className="contact-row" key={e.id}>
        <div><strong>{e.category} &middot; {e.action} &middot; {e.event}</strong>
          <p>{e.doctor} at {e.organization}</p>
          <small>{purpose(e.purpose)} &middot; {new Date(e.created_at).toLocaleString("en-IN")}</small></div>
      </div>)}
      {events.next_cursor&&<button onClick={()=>showHistory(events.next_cursor!)}>Older activity</button>}
    </div>:<>
      {hospital&&matches.filter(m=>m.category).map(m=>{
        const actions=["read","upload"].filter(a=>!items.some(i=>i.match_id===m.id&&i.action===a));
        if(!actions.length)return null;
        return <form method="post" key={m.id} onSubmit={e=>{
          const data=fields(e);
          submit("",{hospital,match_id:m.id,action:data.get("action"),purpose:data.get("purpose"),
            minutes:Number(data.get("minutes"))},"Request sent for patient review.");
        }}>
          <strong>{m.category} &middot; {m.id.slice(0,8)}</strong>
          <label>Requested access<select name="action">{actions.map(a=>
            <option value={a} key={a}>{a==="read"?"Read one version":"Upload one new document"}</option>)}</select></label>
          <label>Purpose<select name="purpose"><option value="encounter_review">Encounter review</option>
            <option value="follow_up">Follow-up</option></select></label>
          <label>Minutes from request<input type="number" required name="minutes" defaultValue={30} min={1} max={1440}/></label>
          <button className="primary">Request permission</button>
        </form>;
      })}
      {!loading&&!items.length&&!hospital&&<p className="note">No requests yet. Confirm a visit before reviewing permissions.</p>}
      {items.map(item=>{
        const read=item.action==="read";
        const route="doctor/"+hospital+"/"+item.id;
        return <article className="grant" key={item.id}>
          <div className="panel-head"><strong>{read?"Read one version":"Upload one document"}</strong>
            <span className="grant-state">{item.state}</span></div>
          <p>{item.category} &middot; {purpose(item.purpose)}</p>
          {!hospital&&<p>{item.doctor} at {item.organization}</p>}
          <small>Request {item.match_id.slice(0,8)} &middot; Until {date(item.expires)}</small>
          {item.version&&<p>{item.version.title} &middot; Version {item.version.number}</p>}
          {!hospital&&item.state==="pending"&&<form method="post" onSubmit={e=>{
            const data=fields(e);
            submit(item.id+"/decision",{approve:true,version_id:data.get("version_id"),
              minutes:Number(data.get("minutes"))},"Permission approved.");
          }}>
            {read?<label>Choose a ready version<select name="version_id" required defaultValue="">
              <option disabled value="">{item.choices?.length?"Select a document":"No ready document in this category"}</option>
              {item.choices?.map(v=><option key={v.id} value={v.id}>{v.title} / {v.occurred_on} / v{v.number}</option>)}
            </select></label>:<p className="note">Allows one new file in this category. It must pass scanning.</p>}
            <label>Allow for up to this many minutes<input name="minutes" type="number" min={1}
              required max={item.minutes} defaultValue={item.minutes}/></label>
            <small>Access ends by the requested deadline. Previous downloads cannot be recalled.</small>
            <div className="form-buttons"><button className="primary" disabled={read&&!item.choices?.length}>
              {read?"Share selected version":"Allow one upload"}</button>
              <button type="button" onClick={()=>submit(item.id+"/decision",{approve:false},"Request rejected.")}>Reject</button>
            </div>
          </form>}
          {!hospital&&["approved","unavailable"].includes(item.state)&&<button
            className="primary" onClick={()=>submit(item.id+"/revoke",{},"Permission revoked.")}>Revoke access</button>}
          {hospital&&item.state==="approved"&&(read?
            <button className="primary" onClick={()=>run(()=>download(hospital,item),"Download started.")}>Download shared version</button>:
            <form method="post" encType="multipart/form-data" onSubmit={e=>{
              const data=fields(e);data.set("category",item.category);
              submit(route+"/upload?purpose="+item.purpose,data,"Document submitted for scanning.");
            }}>
              <label>Encounter title<input name="title" required maxLength={100}/></label>
              <label>Encounter date<input type="date" name="occurred_on" required/></label>
              <label>Synthetic encounter file<input type="file" name="file" accept=".pdf,.png,.jpg,.jpeg" required/></label>
              <small>5 MiB maximum. A submitted file uses this permission even if scanning fails.</small>
              <button className="primary">Submit encounter</button>
            </form>)}
        </article>;
      })}
    </>}
  </fieldset>;
}
