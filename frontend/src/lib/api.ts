const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export async function getJson<T>(
  path: string,
  validate: (value: unknown) => value is T,
  signal: AbortSignal,
): Promise<T> {
  const timeout = AbortSignal.timeout(5000);
  try {
    const response = await fetch(base.replace(/\/$/, "") + path, {
      signal: AbortSignal.any([signal, timeout]),
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
    });
    if (!response.ok) throw new Error("Service error");
    const data: unknown = await response.json();
    if (!validate(data)) throw new Error("Invalid response");
    return data;
  } catch {
    throw new Error(timeout.aborted ? "Request timed out" : "Service unavailable");
  }
}
