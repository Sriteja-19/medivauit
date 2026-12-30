"use client";

import Image from "next/image";
import Link from "next/link";
import { useRef, useState, type FormEvent } from "react";
import { AuthError, session, submit } from "@/services/auth";
import { Brand } from "./Site";

type Mode = "login" | "register" | "forgot-password";

export default function AuthForm({mode}:{mode:Mode}) {
  const [challenge,setChallenge]=useState("");
  const [done,setDone]=useState(false);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [visible,setVisible]=useState(false);
  const heading=useRef<HTMLHeadingElement>(null);
  const login=mode==="login", reset=mode==="forgot-password";
  const title=done ? (reset?"Password updated":"Account verified") : challenge ?
    (reset?"Set a new password":"Verify your account") :
    login?"Welcome back":reset?"Forgot your password?":"Create your account";
  const label=challenge ? (reset?"Reset password":"Verify code") :
    login?"Sign in":reset?"Request reset code":"Create account";

  async function send(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form=event.currentTarget;
    const data=new FormData(form);
    const value=(name:string)=>String(data.get(name)??"");
    setBusy(true);
    setError("");
    try {
      if (challenge) {
        const proof={challenge_id:challenge,code:value("code")};
        if (reset) await submit("password-reset/confirm",{...proof,new_password:value("password")});
        else await submit("otp/verify",proof);
        if(reset) new BroadcastChannel("mv-account").postMessage("changed");
        setDone(true);
      } else if (login) {
        await submit("login",{login:value("login"),password:value("password")});
        if (!await session()) {
          setError("Session cookies are unavailable. Open the site on localhost and allow cookies.");
          return;
        }
        new BroadcastChannel("mv-account").postMessage("changed");
        window.location.replace("/account");
        return;
      } else {
        const handle={login:value("login")};
        const id=reset ? await submit("password-reset",handle) :
          await submit("register",{...handle,password:value("password")});
        setChallenge(id);
      }
      form.reset();
      setVisible(false);
      heading.current?.focus();
    } catch (reason) {
      const status=reason instanceof AuthError ? reason.status : 0;
      setError(status===429?"Too many attempts. Wait a minute and try again.":
        status===401?(challenge?"This code is invalid or expired. Check it or start again.":"Email or password is incorrect."):
        status===422?"Check the test email, password length or six-digit code.":
        status===403?"Open the site at http://localhost:3000 and try again.":
        "We could not reach the account service. Check your connection and try again.");
    } finally {setBusy(false);}
  }

  return <main className="access">
    <aside className="visual">
      <Brand/>
      <div className="visual-body">
        <Image src="/vault.svg" width={600} height={480} alt="" priority/>
        <h2>Your health history,<br/><em>securely connected.</em></h2>
        <p>Explore MediVault with a fictional account.</p>
      </div>
      <div className="visual-note">Local prototype · Synthetic information only</div>
    </aside>
    <section className="form-side">
      <div className="form-head"><Brand/><Link href="/">← Overview</Link></div>
      <div className="fields">
        <span className="badge">{challenge && !done?"Development mock OTP":"Development prototype"}</span>
        <h1 tabIndex={-1} ref={heading}>{title}</h1>
        {done ? <><p>Sign in with your test email and {reset?"new ":""}password.</p>
          <Link className="cta wide" href="/login">Continue to sign in →</Link></> :
        <>
        <p>{challenge?"No email is sent. Run the local command from the backend folder and enter the challenge ID when prompted.":login?"Sign in to your MediVault test account.":reset?"Enter your test email to start password recovery.":"Use a fictional address and a unique test password."}</p>
        {challenge && <div className="proof">
          <code>.&#92;.venv&#92;Scripts&#92;python.exe -m app.modules.mock_otp</code>
          <strong>Challenge ID</strong><code data-testid="challenge">{challenge}</code>
        </div>}
        <form method="post" onSubmit={send} aria-busy={busy} key={challenge}>
          {challenge ? <>
            <label htmlFor="code">Verification code</label>
            <input required id="code" name="code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} pattern="[0-9]{6}" placeholder="6 digits" aria-describedby="code-hint"/>
            <small id="code-hint">Valid for 5 minutes · 5 attempts</small>
          </> : <>
            <label htmlFor="login">Test email</label>
            <input required type="email" name="login" id="login" autoComplete="username" placeholder="name@example.invalid" maxLength={254} pattern=".+[.]invalid" title="Use a fictional email ending in .invalid" aria-describedby="email-hint"/>
            <small id="email-hint">Use an address ending in .invalid</small>
          </>}
          {((!challenge && !reset) || (challenge && reset)) && <>
            <label htmlFor="password">{reset?"New password":"Password"}</label>
            <div className="password">
              <input required type={visible?"text":"password"} id="password" name="password" minLength={15} maxLength={128} autoComplete={login?"current-password":"new-password"} aria-describedby="password-hint"/>
              <button type="button" onClick={()=>setVisible(!visible)} aria-label={visible?"Hide password":"Show password"}>{visible?"Hide":"Show"}</button>
            </div>
            <small id="password-hint">15–128 characters</small>
          </>}
          {login && <Link className="forgot" href="/forgot-password">Forgot password?</Link>}
          {error && <p className="error" role="alert">{error}</p>}
          <button className="cta wide" disabled={busy}>{busy?"Please wait…":label}<span aria-hidden="true">→</span></button>
        </form>
        <div className="alternate">{challenge ?
          <button disabled={busy} onClick={()=>{setChallenge("");setError("");setVisible(false);heading.current?.focus();}}>Start again</button> :
          login ? <>New to MediVault? <Link href="/register">Create account</Link></> :
          <Link href="/login">Back to sign in</Link>}</div>
        </>}
      </div>
      <div className="legal"><Link href="/privacy">Privacy</Link><span>·</span><Link href="/terms">Terms</Link></div>
    </section>
  </main>;
}
