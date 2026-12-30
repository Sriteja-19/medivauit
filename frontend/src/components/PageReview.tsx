"use client";

import {useEffect,useState} from "react";
import DocumentAssistant from "./DocumentAssistant";
import {AuthError} from "@/services/auth";
import {reviewPages,type Review,type Hit} from "@/services/vault";

export default function PageReview({id,vid,version,target,latest}:{latest:boolean;id:string;vid:string;version:string;target?:Hit}){
  const [result,setResult]=useState<Review|null>(null);
  const [index,setIndex]=useState(0);
  const [draft,setDraft]=useState("");
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState("");
  const page=result?.pages[index];
  const dirty=page&&draft!==page.text;

  useEffect(()=>{
    if(!target)return;
    let active=true;
    reviewPages(id,vid,version).then(data=>{
      if(!active)return;
      const selected=data.pages[target.page-1];
      if(!selected||selected.revision!==target.revision){
        setNotice("The page has changed. Search again for current results.");
        return;
      }
      setIndex(target.page-1);
      setDraft(selected.text);
      setResult(data);
    }).catch(()=>{if(active)setNotice("Page unavailable. Refresh the document list.");});
    return ()=>{active=false;};
  },[id,vid,version,target]);

  async function load(save=false){
    setBusy(true);
    setNotice("");
    try{
      const data=await reviewPages(id,vid,version,save&&page?
        {page:page.page,revision:page.revision,text:draft}:undefined);
      setResult(data);
      setDraft(data.pages[index].text);
      if(save)setNotice("Correction saved. Original file unchanged.");
    }catch(error){
      const code=error instanceof AuthError?error.status:0;
      if(code===401)window.location.replace("/login");
      if([401,403,404].includes(code)){setResult(null);setDraft("");setIndex(0);}
      setNotice(code===409?"Page changed or unavailable. Reopen the review to refresh.":
        code===412?"Profile changed. Reload your account.":
        code===429?"Attempt limit reached. Wait one minute.":
        code===413?"Document text exceeds the review limit.":
        "Review unavailable. Check access and try again.");
    }finally{setBusy(false);}
  }
  return <div className="page-review">
    {!page||!result?<button disabled={busy} onClick={()=>void load()}>
      {busy?"Reading pages locally…":"Extract or review text"}</button>:<>
      <div className="panel-head"><strong>Page {page.page} of {result.pages.length}</strong>
        <button disabled={busy} onClick={()=>{
          if(dirty&&!window.confirm("Discard unsaved text?"))return;
          setResult(null);setDraft("");setNotice("");setIndex(0);
        }}>Close review</button></div>
      <p>{page.method==="ocr"?"English OCR":"Digital text"}
        {page.score!==null&&" · Original mean word score "+page.score+"/100"}
        {page.revision>0&&" · Correction "+page.revision}</p>
      <p className="note">Check each suggestion against the original. Word scores do not verify fields.
        {page.mixed&&" Embedded images may contain additional text."}
        {!page.original&&" No readable text found. Enter a transcription below."}</p>
      <dl>{Object.entries(page.fields).map(([field,value])=>
        <div key={field}><dt>{field}</dt><dd>{value||"Needs review"}</dd></div>)}</dl>
      <label>Page text<textarea value={draft} maxLength={16000} rows={8} disabled={busy}
        onChange={e=>{setDraft(e.target.value);setNotice("");}}/></label>
      <p className="note">Saving recalculates suggestions from the text. Use Provider, Date (YYYY-MM-DD) and Report ID followed by a colon and value on separate lines.</p>
      {page.revision>0&&<details><summary>Original extraction</summary><pre>{page.original||"No text"}</pre></details>}
      <div className="form-buttons">
        <button disabled={busy||!dirty} onClick={()=>void load(true)}>Save correction</button>
        {result.pages.length>1&&<select aria-label="Review page" value={index} disabled={busy||dirty}
          onChange={e=>{const next=Number(e.target.value);setIndex(next);
            setDraft(result.pages[next].text);setNotice("");}}>
          {result.pages.map((p,i)=><option key={p.page} value={i}>Page {p.page}</option>)}
        </select>}
      </div>
      {latest&&!dirty&&!busy&&<DocumentAssistant key={vid+":"+version+":"+result.pages.map(p=>p.revision).join(",")}
        id={id} vid={vid} version={version} pages={result.pages}
        open={i=>{setIndex(i);setDraft(result.pages[i].text);setNotice("");}}/>}
    </>}
    {notice&&<p role="status">{notice}</p>}
  </div>;
}
