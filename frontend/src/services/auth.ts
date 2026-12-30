const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export class AuthError extends Error {
  constructor(public status: number) { super("Account request failed"); }
}

export function endpoint(path: string, root = 'auth') {
  const url = new URL(base.replace(/\/$/, "") + "/" + root + "/" + path);
  if (!["localhost", "127.0.0.1"].includes(url.hostname) ||
      !["http:", "https:"].includes(url.protocol) || url.username || url.password) {
    throw new AuthError(503);
  }
  return url;
}

export async function session(access?: string) {
  const url = endpoint("session");
  if (typeof window === "undefined" && url.hostname === "localhost") url.hostname = "127.0.0.1";
  const result = await fetch(url, {
    cache: "no-store", credentials: "include", redirect: "error",
    signal: AbortSignal.timeout(6000),
    headers: access ? {Cookie: "__Host-mv-access=" + access} : {},
  });
  if (result.status === 401) return false;
  if (!result.ok || typeof (await result.json()).user_id !== "string") throw new AuthError(503);
  return true;
}

export async function submit(path: string, data: Record<string, string> = {}) {
  const response = await fetch(endpoint(path), {
    method: "POST", credentials: "include", redirect: "error", cache: "no-store",
    headers: {"Content-Type":"application/json", "X-MediVault-CSRF":"1"},
    body: JSON.stringify(data), signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) throw new AuthError(response.status);
  if (response.status === 204) return "";
  const result = await response.json();
  if (response.status === 202 && typeof result.challenge_id === "string" &&
      result.delivery === "development_mock") return result.challenge_id as string;
  if (result.authenticated === true || result.verified === true) return "";
  throw new AuthError(503);
}

// Re-check after acquiring the cross-tab lock. Never retry a spent refresh token.
export function renew() {
  return navigator.locks.request("medivault-session", async () => {
    if (!await session()) await submit("refresh");
    if (!await session()) throw new AuthError(401);
  });
}
