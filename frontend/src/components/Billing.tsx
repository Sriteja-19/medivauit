"use client";

import {useEffect,useState} from "react";
import {AuthError} from "@/services/auth";
import {billing,type Account,type Action,type Plan,type Order} from "@/services/billing";

const labels={trial:"Start free trial",checkout:"Mock checkout",cancel:"Cancel plan",refund:"Mock refund"};
const money=(n:number)=>new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",
  maximumFractionDigits:0}).format(n);
const date=(n:number)=>new Date(n*1000).toLocaleString("en-IN",
  {dateStyle:"medium",timeStyle:"short",timeZone:"Asia/Kolkata"})+" IST";

function explain(reason:unknown){
  const status=reason instanceof AuthError?reason.status:0;
  if(status===401)window.location.replace("/login");
  if(status===403)return "Unlock the verified admin account again.";
  if(status===412)return "Account changed. Reload this page.";
  if(status===409)return "Plan details changed. Refresh billing before continuing.";
  return "Could not verify billing. Refresh to check the outcome.";
}

export default function Billing({hospital,patient}:Account){
  const [plan,setPlan]=useState<Plan|null>(null);
  const [order,setOrder]=useState<Order|null>(null);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);

  useEffect(()=>{
    let current=true;
    billing({hospital,patient}).then(data=>{if(current)setPlan(data);})
      .catch(reason=>{if(current)setError(explain(reason));});
    return ()=>{current=false;};
  },[hospital,patient]);

  function choose(action:Action){
    if(!plan)return;
    const {offer,revision,invoices}=plan;
    const amount=action==="checkout"?offer.price_inr:action==="refund"?invoices[0].amount:0;
    const days=action==="trial"?offer.trial_days:action==="checkout"?offer.term_days:0;
    setOrder({key:crypto.randomUUID(),action,amount,days,revision});
  }

  async function update(pending?:Order){
    if(busy)return;
    setBusy(true);setError("");
    try{
      setPlan(await billing({hospital,patient},pending));
      setOrder(null);
    }catch(reason){
      setPlan(null);setOrder(null);setError(explain(reason));
    }finally{setBusy(false);}
  }

  return <section className={hospital?"billing":"panel billing"} aria-label="Mock billing">
    <div className="panel-head"><h2>{hospital?"Organization plan":"My plan"}</h2>
      <button disabled={busy} onClick={()=>void update()}>Refresh billing</button></div>
    <p className="note">Development simulation. No real payment, automatic renewal or change to record permissions.</p>
    {error&&<p role="alert" className="error">{error}</p>}
    {!plan&&!error&&<p role="status">Loading plan...</p>}
    {plan&&<>
      <div className="plan-current" role="status">
        <strong>{plan.current}{plan.status!=="basic"&&" / "+plan.status}</strong>
        {plan.ends&&<p>{plan.status==="active"||plan.status==="trial"?"Ends":"Original term end"} {date(plan.ends)}</p>}
      </div>
      <h3>{plan.offer.code} &middot; {money(plan.offer.price_inr)} for {plan.offer.term_days} days</h3>
      {patient&&<p>New claim checklists allow {plan.basic_limit} documents on Basic or {plan.offer.claim_limit} on Plus. Existing lists stay readable.</p>}
      {hospital&&<p>Organization billing is separate from staff roles and patient plans.</p>}
      {plan.actions.includes("trial")&&<p>One free {plan.offer.trial_days}-day trial. Checkout replaces the trial immediately.</p>}
      {plan.actions.includes("refund")&&<p>Simulate a full refund before the original term ends to reopen checkout now.</p>}
      {!order?<div className="form-buttons">
        {plan.actions.map(a=><button key={a} disabled={busy} className={a==="cancel"?"remove":"primary"}
          onClick={()=>choose(a)}>{labels[a]}</button>)}
      </div>:<div className="plan-review">
        <strong>{labels[order.action]} &middot; {plan.offer.code}</strong>
        {order.action==="cancel"?<p>Return to Basic immediately. Paid terms can be refunded separately until the original end date.</p>:
          <p>{order.action==="refund"?"Refund":"Total"} {money(order.amount)}{order.days>0&&" for "+order.days+" days"}. No funds will move.</p>}
        <div className="form-buttons">
          <button className="primary" disabled={busy} onClick={()=>void update(order)}>Confirm {order.action}</button>
          <button disabled={busy} onClick={()=>setOrder(null)}>Go back</button>
        </div>
      </div>}
      {plan.invoices.map(i=><details key={i.id}>
        <summary>Mock invoice &middot; {money(i.amount)} &middot; {i.refunded?"Refunded":"Paid"}</summary>
        <p>{i.plan} &middot; {date(i.issued)} to {date(i.ends)}</p>
        <p>Invoice reference <code>{i.id}</code></p>
        <p className="note">Simulation only. No tax invoice or payment receipt was issued.</p>
      </details>)}
    </>}
  </section>;
}
