import {AuthError,endpoint,renew} from "./auth";

export type FamilyVersion={
  id:string; number:number; title:string; category:string; occurred_on:string; mime:string;
};
export type Relationship={
  id:string; owner:boolean; login:string; status:"pending"|"active"|"revoked"|"declined"|"expired";
  expires:number; alerts?:boolean; alert?:string; muted?:boolean; versions:FamilyVersion[];
};
export type FamilyData={
  items:Relationship[]; choices:FamilyVersion[];
  activity:{id:string; event:string; login:string; title:string|null; number:number|null; created_at:string}[];
};

async function send(path:string,body?:object,method=body?"POST":"GET"){
  const url=endpoint(path,"caregivers");
  if(!path)url.pathname=url.pathname.replace(/\/$/,"");
  const headers=new Headers();
  if(body){
    headers.set("Content-Type","application/json");
    headers.set("X-MediVault-CSRF","1");
    if(path==="invitations")headers.set("Idempotency-Key",crypto.randomUUID());
  }
  const call=()=>fetch(url,{method,headers,body:JSON.stringify(body),
    credentials:"include",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(20000)});
  let result=await call();
  if(result.status===401){await renew();result=await call();}
  if(!result.ok)throw new AuthError(result.status);
  return result;
}

export async function dashboard():Promise<FamilyData>{return (await send("")).json();}
export async function change(path:string,body:object={}){
  await send(path,body,path.endsWith("/settings")?"PATCH":"POST");
}
export async function download(id:string,v:FamilyVersion){
  const data=await (await send(id+"/versions/"+v.id)).blob();
  if(data.type!==v.mime||!data.size)throw new AuthError(503);
  const link=document.createElement("a");
  link.href=URL.createObjectURL(data);
  link.download="family-v"+v.number+"."+(v.mime==="application/pdf"?"pdf":v.mime==="image/png"?"png":"jpg");
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}
