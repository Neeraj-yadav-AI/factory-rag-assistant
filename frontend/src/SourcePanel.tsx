import { useEffect } from "react";

import { pdfUrl, type Source } from "./api.ts";

export function SourcePanel({ source, onClose }: { source: Source; onClose: () => void }) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <aside className="source" aria-label="Source passage">
      <header>
        <div>
          <h2>
            <span className="number">{source.n}</span> {source.source}
          </h2>
          <p>Page {source.page}</p>
        </div>
        <button type="button" className="secondary" onClick={onClose}>
          Close
        </button>
      </header>
      <blockquote>{source.text}</blockquote>
      <a href={pdfUrl(source)} target="_blank" rel="noreferrer">
        Open the PDF at page {source.page}
      </a>
    </aside>
  );
}
