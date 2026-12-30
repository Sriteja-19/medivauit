import {AuthError,endpoint,renew} from "./auth";
import type {Profile} from "./patients";

export type Kind="support"|"export"|"erasure"|"security";
export type Step="reviewing"|"closed"|"referred"|"contained";
export type Ticket={id:string;kind:Kind;status:Step|"withdrawn"|"open";revision:number;created:string};
export type Metrics={hours:number;outcomes:{successful:number;denied:number;failed:number}};
export type Report=Metrics&{expires:number;cases:(Ticket&{actions:Step[]})[];
  pending:{id:string;kind:string;role:string}[]};

async function request(path:string,body?:object,patient?:Profile){
  const url=patient?endpoint("me/requests"+path,"patients"):endpoint(path,"admin");
  const headers=new Headers();
  if(body){
    headers.set("Content-Type","application/json");
    headers.set("X-MediVault-CSRF","1");
    if(patient)headers.set("If-Match",'"'+patient.version+'"');
  }
  const send=()=>fetch(url,{credentials:"include",cache:"no-store",redirect:"error",
    signal:AbortSignal.timeout(12000),method:body?"POST":"GET",headers,
    body:body?JSON.stringify(body):undefined});
  let response=await send();
  if(response.status===401){await renew();response=await send();}
  if(!response.ok)throw new AuthError(response.status);
  return response.json();
}

export async function personal(patient:Profile,kind?:Kind,withdraw?:string):Promise<Ticket[]>{
  if(withdraw)await request("/"+withdraw+"/withdraw",{},patient);
  else if(kind)await request("",{kind},patient);
  const result=await request("",undefined,patient);
  if(result.patient_id!==patient.patient_id)throw new AuthError(412);
  return result.items;
}

export async function dashboard(item?:Ticket,status?:Step):Promise<Report>{
  if(item&&status)await request("cases/"+item.id,{status,revision:item.revision});
  return request("events");
}

export async function exportCounts(){
  const {hours,outcomes}:Metrics=await request("export",{});
  const {successful,denied,failed}=outcomes;
  if(hours!==24||![successful,denied,failed].every(Number.isSafeInteger))throw new AuthError(503);
  const json=JSON.stringify({hours,outcomes:{successful,denied,failed}},null,2);
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([json],{type:"application/json"}));
  link.download="medivault-outcomes.json";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}
