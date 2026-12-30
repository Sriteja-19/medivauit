import {AuthError,endpoint,renew} from "./auth";
import type {Profile} from "./patients";

type DocumentLink={id:string;number:number;title:string;category:string};
type Policy={id:string;insurer:string;reference:string;expires:string;reminders:boolean;revision:number};
type Claim={id:string;policy:string;reference:string;stage:string;revision:number;documents:(DocumentLink|null)[]};
export type Organizer={
  patient_id:string;claim_limit:number;policies:Policy[];documents:DocumentLink[];claims:Claim[];
  donation:{preference:string;revision:number};
  notices:{as_of:string;items:{policy:string;days:number;preview:string}[]};
};

export type Change={path:string;method:"POST"|"PATCH";body:object};

async function request(path:string,patient:Profile,change?:Change){
  const [root,...rest]=path.split("/");
  const url=endpoint(rest.join("/"),root);
  if(!rest.length)url.pathname=url.pathname.slice(0,-1);
  const send=()=>fetch(url,{
    method:change?.method??"GET",cache:"no-store",credentials:"include",redirect:"error",
    signal:AbortSignal.timeout(12000),
    headers:change?{"X-MediVault-CSRF":"1","If-Match":'"'+patient.version+'"',
      "Content-Type":"application/json"}:{},
    body:change?JSON.stringify(change.body):undefined,
  });
  let response=await send();
  if(response.status===401){await renew();response=await send();}
  if(!response.ok)throw new AuthError(response.status);
  return response.json();
}

export async function loadOrganizer(patient:Profile):Promise<Organizer>{
  const data=await request("insurance/policies",patient);
  if(data.patient_id!==patient.patient_id)throw new AuthError(412);
  return data;
}

export async function saveChange(patient:Profile,change:Change){
  await request(change.path,patient,change);
}
