import Image from "next/image";
import Link from "next/link";
import { Header, Footer } from "@/components/Site";

const features = [
  ["Record sharing", "Choose one document version for a verified doctor and set a time limit.",
    "M3 8V5h7l2 3h9v12H3V8Zm0 2h18m-9 2v6m-3-3h6"],
  ["Hospital portal", "Use Teams to review doctor requests and allow individual encounter uploads.",
    "M5 21V3h14v18M2 21h20M12 6v6M9 9h6M10 21v-5h4v5"],
  ["Family access", "Invite up to two caregivers to download selected versions for a limited time.",
    "M15 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M12 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0ZM16 4a3.5 3.5 0 0 1 0 7M17 14q5 1 5 6"],
  ["AI document insights", "Find details in your documents with summaries linked to the original pages.",
    "M10 2Q11 11 19 12Q11 13 10 22Q9 13 1 12Q9 11 10 2ZM19 2v6m-3-3h6M19 17v4m-2-2h4"],
];

export default function Home() {
  return (
    <div id="overview">
      <Header/>
      <main>
        <section className="hero">
          <div className="wrap hero-grid">
            <div>
              <span className="badge">
                <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M9 3h6M10 3v7L4 20h16l-6-10V3M8 14h8" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round"/>
                </svg>
                Development prototype
              </span>
              <h1>Your health history,<br/><em>securely connected.</em></h1>
              <p>MediVault AI is being built to help you organize your medical records and share them with the people you choose.</p>
              <div className="choices"><Link className="cta" href="/register">Create a test account <span aria-hidden="true">→</span></Link>
              <Link href="/workflow">How it works</Link></div>
            </div>
            <Image className="art" src="/vault.svg" width={600} height={480} alt="" priority />
          </div>
        </section>
        <section id="features" className="wrap">
          <h2>Explore the prototype</h2>
          <p>Try sharing with synthetic accounts. Family access is available for two caregivers. AI insights are planned.</p>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {features.map(([title, description, path]) => (
              <article key={title}>
                <div className="icon">
                  <svg width="26" height="26" viewBox="0 0 24 24" aria-hidden="true">
                    <path d={path} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"/>
                  </svg>
                </div>
                <h3>{title}</h3><p>{description}</p>
              </article>
            ))}
          </div>
        </section>
      </main>
      <Footer/>
    </div>
  );
}
