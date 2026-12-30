import {AuthError,endpoint,renew} from "./auth";

export type Action="trial"|"checkout"|"cancel"|"refund";
export type Account={patient?:{version:string;patient_id:string};hospital?:string};
type Invoice={id:string;issued:number;ends:number;amount:number;plan:string;refunded:boolean};
export type Plan={
  mock:true;account:string;status:string;current:string;revision:number;ends:number|null;
  offer:{code:string;price_inr:number;term_days:number;trial_days:number;claim_limit:number};
  basic_limit:number|null;actions:Action[];invoices:Invoice[];
};
export type Order={action:Action;revision:number;amount:number;days:number;key:string};

async function request({hospital,patient}:Account,order?:Order){
  const url=endpoint(hospital?"organizations/"+hospital:"me","subscriptions");
  const headers=new Headers();
  if(order){
    headers.set("Idempotency-Key",order.key);
    headers.set("Content-Type","application/json");
    headers.set("X-MediVault-CSRF","1");
    if(patient)headers.set("If-Match",'"'+patient.version+'"');
  }
  const send=()=>fetch(url,{
    method:order?"POST":"GET",headers,cache:"no-store",credentials:"include",
    redirect:"error",signal:AbortSignal.timeout(12000),
    body:order?JSON.stringify({action:order.action,revision:order.revision,
      amount:order.amount,days:order.days}):undefined,
  });
  let response=await send();
  if(response.status===401){await renew();response=await send();}
  if(!response.ok)throw new AuthError(response.status);
  return response.json();
}

export async function billing(account:Account,order?:Order):Promise<Plan>{
  if(order)await request(account,order);
  const result=await request(account);
  if(!result.mock||result.account!==(account.hospital??account.patient?.patient_id)){
    throw new AuthError(412);
  }
  return result;
}
