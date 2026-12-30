"use client";

import {useState,type FormEvent} from "react";
import {AuthError} from "@/services/auth";
import {searchPages,type Hits,type Hit} from "@/services/vault";

type Props={version:string;categories:string[];open:(hit:Hit)=>void};

export default function VaultSearch({version,categories,open}:Props){
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [result,setResult]=useState<Hits|null>(null);

  function clear(){
    setError("");
    setResult(null);
  }

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const fields=new FormData(event.currentTarget);
    clear();
    setBusy(true);
    try{
      setResult(await searchPages(fields,version));
    }catch(reason){
      const code=reason instanceof AuthError?reason.status:0;
      if(code===401)window.location.replace("/login");
      setError(code===413?"Too many pages. Narrow the dates or category.":
        code===422?"Use up to eight words and check the date range.":
        code===429?"Search limit reached. Wait a minute.":
        code===412?"Your profile changed. Reload before searching.":
        "Search unavailable. Refresh the list and try again.");
    }finally{setBusy(false);}
  }

  return <section className="vault-search" aria-label="Document search">
    <form role="search" method="post" onSubmit={submit} onReset={clear} onChange={clear}>
      <label>Search extracted text
        <input name="query" type="search" placeholder="Provider, report ID or phrase"
          maxLength={100} minLength={2} required autoComplete="off" disabled={busy}/>
      </label>
      <details>
        <summary>Filters and matching</summary>
        <div className="search-filters">
          <label>Document category<select name="category" disabled={busy}>
            <option value="">All categories</option>
            {categories.map(name=><option key={name}>{name}</option>)}
          </select></label>
          <label>Matching<select name="mode" disabled={busy}>
            <option value="hybrid">Hybrid</option><option value="keyword">Exact words</option>
            <option value="vector">Character similarity</option>
          </select></label>
          <label>From date<input type="date" name="after" disabled={busy}/></label>
          <label>Through date<input type="date" name="before" disabled={busy}/></label>
        </div>
      </details>
      <div className="form-buttons">
        <button className="primary" disabled={busy}>{busy?"Searching…":"Search pages"}</button>
        <button type="reset" disabled={busy}>Clear search</button>
      </div>
    </form>
    <p className="note">Only your latest ready versions with saved text are searched.
      Open a document and select Extract or review text to include it.</p>
    {error&&<p role="alert" className="error">{error}</p>}
    {result&&<div>
      <p role="status">{result.items.length?"Top page matches":"No matching pages"} · {result.documents} {result.documents===1?"document":"documents"} searched</p>
      {result.items.map(hit=><article key={hit.version_id+"-"+hit.page}>
        <strong>{hit.title}</strong>
        <p>{hit.occurred_on} · Version {hit.number} · Page {hit.page} · {hit.match==="exact"?"Exact words":"Approximate match"}</p>
        <blockquote>{hit.excerpt}</blockquote>
        <button type="button" onClick={()=>open(hit)}>Review page {hit.page}</button>
      </article>)}
    </div>}
  </section>;
}
