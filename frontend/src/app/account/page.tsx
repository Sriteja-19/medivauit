import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { session } from "@/services/auth";
import Account from "@/components/Account";

export default async function AccountPage() {
  const jar=await cookies();
  const access=jar.get("__Host-mv-access")?.value;
  let active=false;
  try {
    active=!!access && /^[\w-]{43}$/.test(access) && await session(access);
  } catch {
    return <Account state="offline"/>;
  }
  if (!active && !jar.has("__Host-mv-refresh")) redirect("/login");
  return <Account state={active?"active":"renew"}/>;
}
