import { getJson } from "@/lib/api";
import type { Health } from "@/types/health";

function isHealth(value: unknown): value is Health {
  if (!value || typeof value !== "object") return false;
  const data = value as Partial<Health>;
  return data.status === "healthy" && data.service === "medivault-backend" &&
    typeof data.version === "string" && data.version.length > 0 &&
    (data.environment === "development" || data.environment === "test" ||
      data.environment === "production");
}

export function checkHealth(signal: AbortSignal) {
  return getJson("/health", isHealth, signal);
}
