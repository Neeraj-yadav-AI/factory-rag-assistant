import { useEffect, useState } from "react";

import type { Source } from "./api.ts";
import { splitCitations } from "./citations.ts";

export interface EntryData {
  id: number;
  question: string;
  answer: string;
  sources: Source[] | null; // null until the search has finished
  status: "running" | "done" | "stopped" | "failed";
  error?: string;
}

interface Props {
  entry: EntryData;
  selected: number | null;
  onSelect: (source: Source) => void;
}

/** One question with its answer and the passages the model was given. */
export function Entry({ entry, selected, onSelect }: Props) {
  const sources = entry.sources ?? [];
  const waiting = entry.status === "running" && entry.answer === "";
  return (
    <article className="entry">
      <h2>{entry.question}</h2>

      {waiting && <Progress sources={entry.sources} />}

      {entry.answer && (
        <div className="answer" aria-live="polite" aria-busy={entry.status === "running"}>
          {splitCitations(entry.answer, sources.length).map((part, index) =>
            part.type === "text" ? (
              part.text
            ) : (
              <button
                key={index}
                type="button"
                className="citation"
                aria-pressed={selected === part.n}
                aria-label={`Show source ${part.n}`}
                onClick={() => onSelect(sources[part.n - 1])}
              >
                {part.n}
              </button>
            ),
          )}
          {entry.status === "running" && <span className="cursor" aria-hidden="true" />}
        </div>
      )}

      {entry.status === "stopped" && <p className="notice">Stopped.</p>}
      {entry.status === "failed" && (
        <p className="notice error" role="alert">
          {entry.error}
        </p>
      )}

      {sources.length > 0 && (
        <div className="sources">
          <h3>Passages found</h3>
          <ol>
            {sources.map((source) => (
              <li key={source.n}>
                <button type="button" aria-pressed={selected === source.n} onClick={() => onSelect(source)}>
                  <span className="number">{source.n}</span>
                  <span className="file">{source.source}</span>
                  <span className="page">p. {source.page}</span>
                </button>
              </li>
            ))}
          </ol>
        </div>
      )}
    </article>
  );
}

/** A local model can read for a minute before the first word, so show what is happening and for how long. */
function Progress({ sources }: { sources: Source[] | null }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds((value) => value + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <p className="progress">
      <span role="status">
        {sources === null ? "Searching the documents" : `The model is reading ${sources.length} passages`}
      </span>
      <span className="time">{seconds} s</span>
    </p>
  );
}
