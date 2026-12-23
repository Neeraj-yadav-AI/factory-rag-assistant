import { useCallback, useEffect, useState } from "react";

import { fetchDocuments, startIngest, type DocumentList } from "./api.ts";

export function Sidebar() {
  const [list, setList] = useState<DocumentList | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null);
  const [confirming, setConfirming] = useState(false);
  const ingesting = list?.ingesting ?? false;

  const refresh = useCallback(async () => {
    try {
      setList(await fetchDocuments());
      setLoadError(null);
    } catch (error) {
      setLoadError((error as Error).message);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  // Ask again while an ingestion runs (also correct after a page reload) or while the API is not reachable yet.
  const poll = ingesting || loadError !== null;
  useEffect(() => {
    if (!poll) return;
    const timer = setInterval(refresh, 5000);
    return () => clearInterval(timer);
  }, [poll, refresh]);

  async function ingest() {
    setConfirming(false);
    setMessage(null);
    setList((current) => current && { ...current, ingesting: true });
    try {
      const result = await startIngest();
      setMessage({ text: `Indexed ${result.files} documents (${result.chunks} chunks).`, error: false });
    } catch (error) {
      setMessage({ text: (error as Error).message, error: true });
    }
    await refresh();
  }

  return (
    <aside className="sidebar">
      <h1>Factory RAG Assistant</h1>
      <section className="documents">
        <h2>
          Documents <span>{list?.documents.length ?? ""}</span>
        </h2>
        {list?.documents.length === 0 && <p>No PDFs yet. Put some into data/docs, then build the index.</p>}
        <ul>
          {list?.documents.map((document) => (
            <li key={document.name}>
              <a href={`/api/documents/${encodeURIComponent(document.name)}`} target="_blank" rel="noreferrer">
                {document.name}
              </a>
              <span>{document.chunks > 0 ? `${document.chunks} chunks` : "not indexed"}</span>
            </li>
          ))}
        </ul>
      </section>
      <section className="ingest">
        {confirming ? (
          <>
            <p>This reads all PDFs again and replaces the index. Without a graphics card it can take 20 minutes or more.</p>
            <div className="actions">
              <button type="button" className="primary" onClick={ingest}>
                Rebuild index
              </button>
              <button type="button" className="secondary" onClick={() => setConfirming(false)}>
                Cancel
              </button>
            </div>
          </>
        ) : (
          <button type="button" className="secondary" disabled={ingesting || !list || loadError !== null} onClick={() => setConfirming(true)}>
            {ingesting ? "Building index…" : "Ingest documents"}
          </button>
        )}
        {loadError && (
          <p className="notice error" role="alert">
            {loadError} Trying again…
          </p>
        )}
        {message && (
          <p className={message.error ? "notice error" : "notice"} role="status">
            {message.text}
          </p>
        )}
      </section>
    </aside>
  );
}
