"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { session } from "@/services/auth";

export default function AccountLink() {
  const [active, setActive] = useState(false);
  useEffect(() => {
    let live = true;
    const check = () => session().then(value => { if (live) setActive(value); },
      () => { if (live) setActive(false); });
    check();
    window.addEventListener("pageshow",check);
    window.addEventListener("focus",check);
    return () => {live=false; window.removeEventListener("pageshow",check); window.removeEventListener("focus",check);};
  },[]);
  return <div className="actions">{active ? <Link className="pill" href="/account" prefetch={false}>My account</Link> :
    <><Link href="/login">Sign in</Link><Link className="pill" href="/register">Create account</Link></>}</div>;
}
