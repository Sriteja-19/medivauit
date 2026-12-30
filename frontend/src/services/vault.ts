import { AuthError, endpoint, renew } from "./auth";

export type State = "pending"|"ready"|"blocked"|"rejected";
export type RecordRow = {id:string; title:string; occurred_on:string; category:string; state:State; number:number};
export type Version = {id:string; number:number; state:State; size:number; mime:string; created_at:string};
export type Detail = Pick<RecordRow,"id"|"title"|"category"|"occurred_on"> & {versions:Version[]};
export type Activity = {id:string;title:string;number:number|null;action:string;created_at:string};

async function send(path:string,method="GET",version?:string,body?:FormData|string) {
  const url=endpoint(path,"records");
  if(!path) url.pathname=url.pathname.replace(/\/$/,"");
  const headers=new Headers();
  if(version){
    headers.set("X-MediVault-CSRF","1");
    headers.set("If-Match",'"'+version+'"');
  }
  if(typeof body==="string")headers.set("Content-Type","application/json");
  else if(body)headers.set("Idempotency-Key",crypto.randomUUID());
  const call=()=>fetch(url,{method,headers,body,credentials:"include",cache:"no-store",
    redirect:"error",signal:AbortSignal.timeout(path.endsWith("/ask")?125000:path.endsWith("/extract")?55000:25000)});
  let result=await call();
  if(result.status===401){await renew();result=await call();}
  if(!result.ok)throw new AuthError(result.status);
  return result;
}

export type Hit={record_id:string;version_id:string;title:string;number:number;page:number;
  occurred_on:string;revision:number;excerpt:string;match:"exact"|"approximate"};
export type Hits={items:Hit[];documents:number};
export async function searchPages(form:FormData,version:string):Promise<Hits>{
  const fields=Object.fromEntries(Array.from(form).filter(([,value])=>value!==""));
  return (await send("search","POST",version,JSON.stringify(fields))).json();
}

export type Review={version:string;pipeline:string;pages:Array<{
  page:number;method:"digital"|"ocr";score:number|null;mixed:boolean;
  revision:number;original:string;text:string;fields:Record<string,string>;
}>};
export async function reviewPages(id:string,vid:string,version:string,
  correction?:{page:number;revision:number;text:string}):Promise<Review>{
  const path=id+"/versions/"+vid+(correction?"/corrections":"/extract");
  return (await send(path,"POST",version,correction?JSON.stringify(correction):undefined)).json();
}

export async function list():Promise<RecordRow[]> {return (await (await send("")).json()).items;}
export async function detail(id:string):Promise<Detail>{return (await send(id)).json();}
export async function events():Promise<Activity[]>{return (await (await send("activity")).json()).items;}
export async function upload(form:FormData,version:string):Promise<string>{
  return (await (await send("","POST",version,form)).json()).id;
}
export async function remove(id:string,version:string){await send(id,"DELETE",version);}
export async function retry(id:string,v:string,version:string){
  await send(id+"/versions/"+v+"/retry","POST",version);
}
export async function download(id:string,v:Version){
  const response=await send(id+"/versions/"+v.id+"/content");
  const data=await response.blob();
  if(data.size!==v.size||data.type!==v.mime)throw new AuthError(503);
  const link=document.createElement("a");
  link.href=URL.createObjectURL(data);
  link.download="document-v"+v.number+"."+(v.mime==="application/pdf"?"pdf":v.mime==="image/jpeg"?"jpg":"png");
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}

export type Answer={
  receipt:string;status:"answered"|"abstained"|"conflict";conflicts:string[];
  facts:Array<{field:string;value:string;quote:string;page:number;revision:number;method:string}>;
};
export async function ask(id:string,vid:string,version:string,question:string,revisions:number[]):Promise<Answer>{
  return (await send(id+"/versions/"+vid+"/ask","POST",version,JSON.stringify({question,revisions}))).json();
}
export async function rate(id:string,vid:string,version:string,receipt:string,helpful:boolean){
  await send(id+"/versions/"+vid+"/answers/"+receipt+"/feedback","POST",version,JSON.stringify({helpful}));
}
