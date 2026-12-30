export interface StreamEvent {
  event: string;
  data: { message?: string; node?: string; data?: unknown };
}

/** An error whose message was written by our server for people to read. */
export class ServerError extends Error {}

/** Fired when the session has ended, so the app can show the sign-in page. */
export const signedOut = new EventTarget();

async function check(response: Response, url: string) {
  if (response.ok) return;
  if (response.status === 401 && !url.startsWith("/api/auth/")) signedOut.dispatchEvent(new Event("signout"));
  const body = await response.json().catch(() => null);
  throw new ServerError(
    typeof body?.detail === "string" ? body.detail : `The server returned an error (${response.status}).`,
  );
}

export async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url);
  await check(response, url);
  return response.json();
}

export async function sendJson<T>(method: "POST" | "PUT", url: string, body?: unknown): Promise<T> {
  const response = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  await check(response, url);
  return response.json();
}

/** POST a body and call onEvent for each server-sent event in the reply. */
export async function postStream(
  url: string,
  body: unknown,
  signal: AbortSignal,
  onEvent: (event: StreamEvent) => void,
) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  await check(response, url);

  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) return;
    buffer += value;
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop()!;
    for (const block of blocks) {
      const event = block.match(/^event: (.*)$/m)?.[1];
      const data = block.match(/^data: (.*)$/m)?.[1];
      if (event && data) onEvent({ event, data: JSON.parse(data) });
    }
  }
}

export function explainError(error: unknown): string {
  if (error instanceof ServerError) return error.message;
  const text = error instanceof Error ? error.message : String(error);
  if (/PerDay|requests per day/i.test(text))
    return "Today's free Gemini limit is used up. It resets at midnight Pacific time. You can still look around.";
  if (/RESOURCE_EXHAUSTED|\b429\b/.test(text))
    return "Gemini's request limit was reached. Wait a minute, then run it again.";
  if (/UNAVAILABLE|\b503\b/.test(text)) return "Gemini is busy right now. Run it again in a moment.";
  if (/Failed to fetch|NetworkError|network error/i.test(text))
    return "The backend can't be reached. Check that the Python server is running, then try again.";
  return text.length > 280 ? `${text.slice(0, 280)}…` : text;
}

export const formatDate = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

export const formatTime = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export const formatMoney = (value: number) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", notation: "compact" }).format(value);
