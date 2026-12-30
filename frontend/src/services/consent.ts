import {AuthError,endpoint,renew} from "./auth";

export type Share = {
  id:string; match_id:string; category:string; purpose:string; action:"read"|"upload";
  state:string; expires:number; doctor?:string; organization?:string; minutes?:number;
  version?:{id:string; number:number; title:string; mime:string};
  choices?:{id:string; number:number; title:string; occurred_on:string}[];
};
export type Activity = {id:string; event:string; doctor:string; organization:string;
  category:string; action:string; purpose:string; created_at:string; consent:string};
export type History = {items:Activity[]; next_cursor:string|null};

async function send(path:string,body?:object) {
  const [route,query]=path.split("?");
  const url=endpoint(route,"consents");
  if(!route)url.pathname=url.pathname.replace(/\/$/,"");
  if(query)url.search=query;
  const headers=new Headers();
  if(body){
    headers.set("X-MediVault-CSRF","1");
    headers.set("Idempotency-Key",crypto.randomUUID());
    if(!(body instanceof FormData))headers.set("Content-Type","application/json");
  }
  const call=()=>fetch(url,{credentials:"include",cache:"no-store",redirect:"error",
    signal:AbortSignal.timeout(25000),headers,method:body?"POST":"GET",
    body:body instanceof FormData?body:JSON.stringify(body)});
  let response=await call();
  if(response.status===401){await renew();response=await call();}
  if(!response.ok)throw new AuthError(response.status);
  return response;
}

export async function list(hospital?:string):Promise<Share[]> {
  return (await (await send(hospital?"doctor/"+hospital:"")).json()).items;
}

export async function history(before?:string):Promise<History>{
  const url=endpoint("me/access-history","patients");
  if(before)url.searchParams.set("before",before);
  const result=await fetch(url,{credentials:"include",cache:"no-store",redirect:"error",
    signal:AbortSignal.timeout(12000)});
  if(!result.ok)throw new AuthError(result.status);
  return result.json();
}

export async function save(route:string,body:object){await send(route,body);}

export async function download(hospital:string,item:Share){
  const v=item.version;
  if(!v)throw new AuthError(404);
  const response=await send("doctor/"+hospital+"/"+item.id+"/versions/"+v.id+"?purpose="+item.purpose);
  const blob=await response.blob();
  if(!blob.size||blob.type!==v.mime)throw new AuthError(503);
  const link=document.createElement("a");
  link.href=URL.createObjectURL(blob);
  link.download="shared-v"+v.number+"."+(v.mime==="application/pdf"?"pdf":v.mime==="image/png"?"png":"jpg");
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}
