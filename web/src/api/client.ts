/** fetch wrapper: returns parsed JSON or throws an Error whose message can be shown to the user as is. */
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, init);
  if (!resp.ok) {
    const body: { detail?: unknown } = await resp.json().catch(() => ({}));
    throw new Error(errorMessage(body.detail, resp.status));
  }
  return resp.json() as Promise<T>;
}

function errorMessage(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object" && "errors" in detail && Array.isArray(detail.errors)) {
    return detail.errors.join("\n");
  }
  return `Request failed (${status}).`;
}

export const postJson = <T>(path: string, body: unknown) =>
  api<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
