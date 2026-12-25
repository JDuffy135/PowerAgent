export class AccountRequestError extends Error {
  constructor(message: string, readonly fields: string[] = [], readonly status?: number) { super(message); }
}

export async function accountRequest<T>(username: string, path: string, signal: AbortSignal,
  body?: object, timeout = 10000): Promise<T> {
  const response = await fetch("/api/" + path, {
    cache: "no-store",
    signal: AbortSignal.any([signal, AbortSignal.timeout(timeout)]),
    headers: { "X-PowerAgent-Account": username, ...(body && {
      "Content-Type": "application/json", "X-PowerAgent": "1",
    }) },
    ...(body && { method: "POST", body: JSON.stringify(body) }),
  });
  const result = await response.json();
  if (!response.ok) {
    const { detail, fields } = result;
    throw new AccountRequestError(detail?.message ?? detail ?? "Request failed. Try again.",
      detail?.field ? [detail.field] : fields, response.status);
  }
  return result;
}

