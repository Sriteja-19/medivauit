import { AuthError, endpoint, renew } from "./auth";

export type Member = {
  operator: boolean; id: string; hospital: string; name: string; kind: string;
  role: "Admin" | "Doctor" | "Nurse" | "Receptionist";
  status: "active" | "invited"; factor: string | null;
  approved: boolean | null; verified: boolean;
};
export type Overview = {
  memberships: Member[];
  requests: {id:string; name:string; role:string}[];
};
export type Person = {id:string; role:string; login:string; status:string};
export type Match = {id:string; confirmed:boolean; category:string | null};

export async function hospital<T>(path="", body?:object, root:"hospitals"|"emergency"="hospitals"):Promise<T> {
  const url=endpoint(path,root);
  if(!path)url.pathname=url.pathname.replace(/\/$/,"");
  const send=()=>fetch(url,{
    method:body?"POST":"GET",credentials:"include",cache:"no-store",redirect:"error",
    signal:AbortSignal.timeout(12000),
    headers:body?{"Content-Type":"application/json","X-MediVault-CSRF":"1"}:{},
    body:body?JSON.stringify(body):undefined,
  });
  let result=await send();
  if(result.status===401){await renew();result=await send();}
  if(!result.ok)throw new AuthError(result.status);
  return result.json();
}

type Challenge = {id:string} & (
  {action:"enroll"; options:PublicKeyCredentialCreationOptionsJSON} |
  {action:"unlock"; options:PublicKeyCredentialRequestOptionsJSON}
);

export async function passkey(id:string) {
  const challenge=await hospital<Challenge>(id+"/passkey",{});
  const credential=challenge.action==="enroll"
    ? await navigator.credentials.create({publicKey:PublicKeyCredential.parseCreationOptionsFromJSON(challenge.options)})
    : await navigator.credentials.get({publicKey:PublicKeyCredential.parseRequestOptionsFromJSON(challenge.options)});
  if(!(credential instanceof PublicKeyCredential))throw new Error("Verification cancelled");
  return hospital<{state:string}>(id+"/verify",{id:challenge.id,credential:credential.toJSON()});
}
