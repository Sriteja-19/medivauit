import Image from "next/image";
import Link from "next/link";
import Connection from "./Connection";
import AccountLink from "./AccountLink";

export function Brand() {
  return <Link prefetch={false} href="/" className="brand">
    <Image src="/mark.svg" width={35} height={38} alt="" />
    <span>MediVault <b>AI</b></span>
  </Link>;
}

const links = [["/#features","Product"],["/workflow","How it works"],["/hospitals","For hospitals"],["/about","About"]];
export function Header() {
  const items = links.map(([url,title])=><Link prefetch={false} href={url} key={url}>{title}</Link>);
  return <header><div className="wrap flex items-center justify-between">
    <Brand/><nav aria-label="Main">{items}</nav><AccountLink/>
    <details className="compact"><summary aria-label="Menu"><svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 5h18M3 12h18M3 19h18" stroke="currentColor" strokeWidth="2"/></svg></summary>
      <div>{items}<Link prefetch={false} href="/register">Create account</Link></div>
    </details>
  </div></header>;
}

export function Footer() {
  return <footer><div className="wrap">
    <div className="footrow"><Brand/><div className="footlinks">
    <Link prefetch={false} href="/about">About</Link><Link prefetch={false} href="/contact">Contact</Link>
    <Link prefetch={false} href="/privacy">Privacy</Link><Link prefetch={false} href="/terms">Terms</Link>
    </div><Connection/></div>
    <p>Local development prototype · Use synthetic information only.</p>
  </div></footer>;
}
