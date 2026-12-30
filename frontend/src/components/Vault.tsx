"use client";

import { useEffect, useState, type FormEvent } from "react";
import { AuthError } from "@/services/auth";
import VaultSearch from "./VaultSearch";
import PageReview from "./PageReview";
import * as vault from "@/services/vault";

const labels={pending:"Scanning",ready:"Ready",blocked:"Scan unavailable",rejected:"Rejected"};
const categories=["Lab report","Prescription","Radiology","Discharge summary","Bill","Insurance"];

function explain(error:unknown){
  const code=error instanceof AuthError ? error.status : 0;
  if(code===401)window.location.replace("/login");
  if(code===409)return "This file is already in your vault or the version is unavailable.";
  if(code===413)return "Choose a file up to 5 MiB.";
  if(code===415)return "Use a PDF, JPG or PNG with a matching file extension.";
  if(code===422)return "Check the title, document date and file.";
  if(code===412)return "Your profile changed. Reload the page before uploading.";
  if(code===429)return "Too many requests. Wait one minute before trying again.";
  return "Could not complete the request. Refresh the list and check your connection.";
}

export default function Vault({version,refreshTimeline}:{version:string;refreshTimeline:()=>void}){
  const [rows,setRows]=useState<vault.RecordRow[]>([]);
  const [active,setActive]=useState<vault.Detail|null>(null);
  const [history,setHistory]=useState<vault.Activity[]|null>(null);
  const [form,setForm]=useState(false);
  const [busy,setBusy]=useState(false);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");
  const [refresh,setRefresh]=useState(0);
  const [selected,setSelected]=useState("");
  const [notice,setNotice]=useState("");

  useEffect(()=>{
    let live=true;
    let timer:number|undefined;
    async function load(){
      try{
        const items=await vault.list();
        const current=selected?await vault.detail(selected):null;
        if(!live)return;
        setRows(items);setActive(current);
        if(items.some(i=>i.state==="pending")||current?.versions.some(v=>v.state==="pending")){
          timer=window.setTimeout(load,4000);
        }else refreshTimeline();
      }catch(reason){if(live)setError(explain(reason));}
      finally{if(live)setLoading(false);}
    }
    load();
    return ()=>{live=false;window.clearTimeout(timer);};
  },[refresh,selected,refreshTimeline]);

  const [hit,setHit]=useState<vault.Hit|null>(null);

  function open(id="",target:vault.Hit|null=null){
    setHit(target);
    setLoading(true);setActive(null);setHistory(null);setForm(false);setError("");
    setNotice("");setSelected(id);setRefresh(n=>n+1);
  }

  async function attempt(task:()=>Promise<void>){
    if(busy)return;
    setBusy(true);setError("");setNotice("");
    try{await task();}catch(reason){setError(explain(reason));}
    finally{setBusy(false);}
  }

  function save(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    const data=new FormData(e.currentTarget);
    const file=data.get("file");
    if(!(file instanceof File)||file.size===0){setError("Select a non-empty file.");return;}
    if(file.size>5242880){setError("Choose a file up to 5 MiB.");return;}
    if(active){
      data.set("record_id",active.id);
      data.set("title",active.title);
      data.set("occurred_on",active.occurred_on);
      data.set("category",active.category);
    }
    attempt(async()=>{open(await vault.upload(data,version));});
  }

  return <section className="panel vault">
    <div className="panel-head">
      <h2>{form?(active?"New version":"Upload a document"):history?"Recent activity":active?.title??"My documents"}</h2>
      {form||selected||history?<button disabled={busy} onClick={()=>open()}>← All documents</button>:
        <button disabled={busy} onClick={()=>attempt(async()=>setHistory(await vault.events()))}>View activity</button>}
    </div>
    {error&&<p role="alert" className="error">{error}</p>}
    {notice&&<p role="status" className="saved">{notice}</p>}
    {form?<form method="post" encType="multipart/form-data" onSubmit={save}>
      {active?<p className="note">{active.title} · Earlier versions stay available.</p>:<>
        <label>Document title<input required maxLength={100} name="title" placeholder="Sample lab report"/></label>
        <label>Category<select name="category">{categories.map(c=><option key={c}>{c}</option>)}</select></label>
        <label>Document date<input type="date" name="occurred_on" required max={new Date().toISOString().slice(0,10)}/></label>
      </>}
      <label>Choose a synthetic file<input type="file" name="file" required accept=".pdf,.jpg,.jpeg,.png"/></label>
      <p className="note">PDF, JPG or PNG · Up to 5 MiB. Only files that pass local checks can be downloaded.</p>
      <div className="form-buttons">
        <button className="primary" disabled={busy}>{busy?"Uploading…":"Upload for scanning"}</button>
        <button disabled={busy} type="button" onClick={()=>{setForm(false);setError("");}}>Cancel</button>
      </div>
    </form>:history?<>{history.length===0&&<p className="note">No activity yet.</p>}
      {history.map(item=><div className="contact-row" key={item.id}><div><strong>{item.title}</strong>
        <p>{item.number?"Version "+item.number+" · ":""}{item.action}</p></div>
        <small>{new Date(item.created_at).toLocaleString("en-IN")}</small></div>)}</>:
    loading?<p role="status" className="note">Loading documents…</p>:active?<>

      <p className="note">{active.category} · {active.occurred_on}</p>
      <h3>Version history</h3>
      {active.versions.map(v=><div key={v.id} className="contact-row">
        <div><strong>Version {v.number}</strong><p>{v.mime.split("/")[1].toUpperCase()} · {Math.ceil(v.size/1024)} KiB</p>
        <p role="status" className={"verdict "+v.state}>{labels[v.state]}</p></div>
        {v.state==="ready"&&<button disabled={busy} onClick={()=>attempt(()=>vault.download(active.id,v))}>Download</button>}
        {(v.state==="blocked"||v.state==="pending")&&<button disabled={busy} onClick={()=>attempt(async()=>{
          await vault.retry(active.id,v.id,version);open(active.id);
        })}>Retry scan</button>}
        {v.state==="ready"&&<PageReview latest={v.number===Math.max(...active.versions.map(item=>item.number))} id={active.id} vid={v.id} version={version}
          target={hit?.version_id===v.id?hit:undefined}/>}
        {v.state==="rejected"&&<small>File did not pass safety checks.</small>}
      </div>)}
      <div className="form-buttons"><button className="primary" disabled={busy} onClick={()=>setForm(true)}>Add version</button>
        <button className="remove" disabled={busy} onClick={()=>{
          if(window.confirm("Request deletion of every version? Access will stop immediately. Files remain stored pending retention review."))
            attempt(async()=>{await vault.remove(active.id,version);open();setNotice("Deletion requested. All versions are now hidden.");});
        }}>Request deletion</button></div>
    </>:<>
      <VaultSearch key={refresh} version={version} categories={categories}
        open={target=>open(target.record_id,target)}/>
      {rows.length===0&&!error&&<div className="empty"><h3>No documents yet</h3><p>Add a synthetic medical document to your private vault.</p></div>}
      {rows.map(row=><div className="contact-row" key={row.id}>
        <div><button onClick={()=>open(row.id)}>{row.title}</button><p>{row.category} · {row.occurred_on}</p></div>
        <span className={"verdict "+row.state}>v{row.number} · {labels[row.state]}</span>
      </div>)}
      <div className="form-buttons"><button disabled={busy} className="primary" onClick={()=>{setForm(true);setError("");setNotice("");}}>Upload document</button>
      <button onClick={()=>open()}>Refresh list</button></div>
    </>}
  </section>;
}
