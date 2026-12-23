import { SseParser } from "./sse.ts";

export interface Source {
  n: number;
  source: string;
  page: number;
  text: string;
}

export interface DocumentInfo {
  name: string;
  chunks: number;
}

export interface DocumentList {
  documents: DocumentInfo[];
  ingesting: boolean;
}

export interface StreamHandlers {
  onSources: (sources: Source[]) => void;
  onToken: (text: string) => void;
}

/** FastAPI puts the reason for an error into "detail". */
async function checked(response: Response): Promise<Response> {
  if (response.ok) return response;
  const body = await response.json().catch(() => null);
  const detail = typeof body?.detail === "string" ? body.detail : null;
  throw new Error(detail ?? `The server answered with status ${response.status}. Is the API running?`);
}

export async function fetchDocuments(): Promise<DocumentList> {
  return (await checked(await fetch("/api/documents"))).json();
}

export async function startIngest(): Promise<{ files: number; chunks: number }> {
  return (await checked(await fetch("/api/ingest", { method: "POST" }))).json();
}

export function pdfUrl(source: Source): string {
  return `/api/documents/${encodeURIComponent(source.source)}#page=${source.page}`;
}

/** Ask a question. Resolves when the answer is complete and rejects if it fails or is stopped. */
export async function askStream(question: string, handlers: StreamHandlers, signal: AbortSignal): Promise<void> {
  const response = await checked(
    await fetch("/api/ask/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
      signal,
    }),
  );
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  const parser = new SseParser();
  while (true) {
    const { done, value } = await reader.read();
    if (done) throw new Error("The connection ended before the answer was complete.");
    for (const { event, data } of parser.push(value)) {
      if (event === "sources") handlers.onSources((data as { sources: Source[] }).sources);
      else if (event === "token") handlers.onToken((data as { text: string }).text);
      else if (event === "error") throw new Error((data as { message: string }).message);
      else if (event === "done") return;
    }
  }
}
