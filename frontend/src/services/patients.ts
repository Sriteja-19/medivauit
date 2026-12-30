import { AuthError, endpoint, renew } from "./auth";

export type Contact = {id:string; name:string; relationship:string; email:string};
export type Profile = {
  patient_id:string; display_name:string; city:string; birth_date:string|null;
  mask_id:boolean; date_style:"long"|"short"; version:string; contacts:Contact[];
};
export type Entry = {id:string; title:string; occurred_on:string};

async function request(path:string, method="GET", data?:object, version?:string) {
  const send=()=>fetch(endpoint("me"+path,"patients"),{
    method,credentials:"include",cache:"no-store",redirect:"error",
    signal:AbortSignal.timeout(10000),
    headers:version ? {"X-MediVault-CSRF":"1","If-Match":'"'+version+'"',
      "Content-Type":"application/json"}:{},
    body:data ? JSON.stringify(data):undefined,
  });
  let response=await send();
  if(response.status===401) {await renew();response=await send();}
  if(!response.ok) throw new AuthError(response.status);
  return response.json();
}

export async function profile(path="",method="GET",data?:object,version?:string):Promise<Profile> {
  const result=await request(path,method,data,version);
  if(typeof result?.patient_id!=="string" || typeof result.version!=="string" ||
     !Array.isArray(result.contacts)) throw new AuthError(503);
  return result;
}

export async function timeline(id:string):Promise<Entry[]> {
  const result=await request("/timeline");
  if(result?.patient_id!==id || !Array.isArray(result.items)) throw new AuthError(412);
  return result.items;
}
