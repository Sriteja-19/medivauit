"use client";

import {useState,type FormEvent} from "react";
import {AuthError} from "@/services/auth";
import {ask,rate,type Answer,type Review} from "@/services/vault";

type Props={id:string;vid:string;version:string;pages:Review["pages"];open:(index:number)=>void};

export default function DocumentAssistant({id,vid,version,pages,open}:Props){
  const [answer,setAnswer]=useState<Answer|null>(null);
  const [busy,setBusy]=useState(false);
  const [rated,setRated]=useState(false);
  const [error,setError]=useState("");

  function failure(reason:unknown){
    const code=reason instanceof AuthError?reason.status:0;
    if(code===401)window.location.replace("/login");
    setError(code===429?"Request limit reached. Wait a minute.":
      code===409||code===412?"The record or rating changed. Reopen this document.":
      "Request failed. Check access or try again later.");
  }

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const question=String(new FormData(event.currentTarget).get("question"));
    setAnswer(null);setBusy(true);setError("");setRated(false);
    try{setAnswer(await ask(id,vid,version,question,pages.map(p=>p.revision)));}
    catch(reason){failure(reason);}
    finally{setBusy(false);}
  }

  async function feedback(helpful:boolean){
    if(!answer)return;
    setBusy(true);setError("");
    try{await rate(id,vid,version,answer.receipt,helpful);setRated(true);}
    catch(reason){failure(reason);}
    finally{setBusy(false);}
  }

  return <section className="document-assistant" aria-label="Document assistant">
    <h4>Ask about this document</h4>
    <p className="note">Synthetic pilot. Check saved text for a provider, date, report ID or category.
      Summaries list those fields only. No medical advice.</p>
    <form method="post" onSubmit={submit} onChange={()=>{setAnswer(null);setError("");}}>
      <label>Question<input name="question" defaultValue="Summary" required maxLength={160}
        autoComplete="off" disabled={busy}/></label>
      <button disabled={busy}>Ask locally</button>
    </form>
    {busy&&<p role="status">{answer?"Saving rating...":"Checking saved pages locally..."}</p>}
    {error&&<p role="alert">{error}</p>}
    {answer&&<div aria-live="polite">
      {answer.status==="abstained"&&<p>No supported answer. Try <em>Show providers</em> or <em>List dates</em>.</p>}
      {answer.status==="conflict"&&<strong>Sources disagree on {answer.conflicts.join(", ")}. Check each page.</strong>}
      {answer.facts.map((f,i)=><blockquote key={i}>{f.quote}
        <button type="button" onClick={()=>open(f.page-1)}>Source page {f.page} ({f.revision?"edit "+f.revision:f.method})</button>
      </blockquote>)}
      {rated?<p>Rating saved</p>:<div className="form-buttons">Was this helpful?
        <button disabled={busy} type="button" onClick={()=>void feedback(true)}>Helpful</button>
        <button disabled={busy} type="button" onClick={()=>void feedback(false)}>Not helpful</button>
      </div>}
    </div>}
  </section>;
}
