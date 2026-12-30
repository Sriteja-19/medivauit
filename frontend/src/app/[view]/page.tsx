import Link from "next/link";
import { notFound } from "next/navigation";
import { Header, Footer } from "@/components/Site";
import AuthForm from "@/components/AuthForm";

const pages = {
  workflow: ["How it works","Start with a test account","Register with a fictional email ending in .invalid, verify the local development code, then sign in. Open My account to edit your test profile, manage fictional contacts and upload synthetic PDF, JPG or PNG files to the vault.","Sharing in Teams","Confirm a synthetic visit, then review the doctor, purpose and expiry. Choose a ready version or allow one new upload. You can reject a request, revoke permission and review access history."],
  hospitals: ["For hospitals","A patient-led handoff","A verified doctor can request one version or one upload for a confirmed synthetic encounter. A patient identifier alone will never grant access.","Availability","Sign in and open Teams to register a fictional clinic or hospital. A local operator reviews each staff enrollment. Only synthetic sharing is available. No real hospitals are connected."],
  about: ["About MediVault AI","One place for a patient’s own records","MediVault AI is a local prototype for patients, families and care teams in India. Our aim is to make it easier to find records and decide who may see them.","What you can try","Try sign-in, account recovery and the patient dashboard using fictional details. Clinical features are planned. Pricing has not been finalized and there are no paid plans here."],
  contact: ["Contact","Feedback for the prototype","Share feedback directly with the person who provided your local build. Include the page name, the step you tried and what happened.","Keep health data private","Leave out passwords, verification codes, medical details and screenshots containing personal information. This build has no monitored support or medical advice channel."],
  privacy: ["Privacy notice · Draft","What stays on this computer","This prototype stores fictional email addresses, password hashes, challenges, sessions, profiles, preferences and emergency contacts in local PostgreSQL. Teams stores synthetic organization details, roles, public passkey credentials, match requests, draft categories, consent decisions and access history. Family stores invitations, named recipients, selected version references, alert preferences and activity. Uploaded synthetic documents are encrypted locally. Titles and other metadata are stored in the local database. Deletion requests block access immediately while files await retention review. Removed contacts are archived. No contacts are notified. Authentication events include a request identifier, time, operation and result. Session cookies are required to sign in.","Your choices","Use fictional information only. Revoke permission in Teams or Family to stop further access. Previous downloads cannot be recalled. Signing out revokes the current session. It does not delete your account. Retention and deletion policies are still under review."],
  terms: ["Terms of use · Draft","Local evaluation only","Use the prototype with synthetic accounts and unique test passwords. Do not enter real patient records, share access codes or use this build to deliver care.","Scope of this preview","This prototype cannot provide diagnosis, medical advice or emergency assistance. Proposed features and pricing are subject to change."],
};

export default async function View({params}:{params:Promise<{view:string}>}) {
  const {view}=await params;
  if (view==="login" || view==="register" || view==="forgot-password") return <AuthForm key={view} mode={view}/>;
  if (!Object.hasOwn(pages,view)) notFound();
  const [title,one,first,two,second]=pages[view as keyof typeof pages];
  return <><Header/><main className="reading">
    <Link href="/">← Back to overview</Link><h1>{title}</h1>
    <h2>{one}</h2><p>{first}</p><h2>{two}</h2><p>{second}</p>
    <Link href="/register" className="cta">Create a test account →</Link>
  </main><Footer/></>;
}
