import { useEffect, useRef, useState } from "react";

import { askStream, type Source } from "./api.ts";
import { Entry, type EntryData } from "./Entry.tsx";
import { QuestionForm } from "./QuestionForm.tsx";
import { Sidebar } from "./Sidebar.tsx";
import { SourcePanel } from "./SourcePanel.tsx";

const EXAMPLES = [
  "What is the operating temperature range of the Compute Module 4?",
  "How often should high-pressure steam traps be tested?",
  "What does a cavitating pump sound like?",
  "What VIN input voltage range does the Arduino Nano ESP32 accept?",
];

export function App() {
  const [entries, setEntries] = useState<EntryData[]>([]);
  const [selected, setSelected] = useState<{ entryId: number; source: Source } | null>(null);
  const abort = useRef<AbortController | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const busy = entries.at(-1)?.status === "running";

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [entries.length]);

  async function ask(question: string) {
    const id = Date.now();
    const update = (change: (entry: EntryData) => Partial<EntryData>) =>
      setEntries((all) => all.map((entry) => (entry.id === id ? { ...entry, ...change(entry) } : entry)));

    setEntries((all) => [...all, { id, question, answer: "", sources: null, status: "running" }]);
    setSelected(null);
    const controller = new AbortController();
    abort.current = controller;
    try {
      await askStream(
        question,
        {
          onSources: (sources) => update(() => ({ sources })),
          onToken: (text) => update((entry) => ({ answer: entry.answer + text })),
        },
        controller.signal,
      );
      update(() => ({ status: "done" }));
    } catch (error) {
      if (controller.signal.aborted) update(() => ({ status: "stopped" }));
      else update(() => ({ status: "failed", error: error instanceof Error ? error.message : String(error) }));
    }
  }

  return (
    <div className={selected ? "layout with-source" : "layout"}>
      <Sidebar />
      <main>
        <div className="thread">
          {entries.length === 0 && (
            <section className="intro">
              <h2>Ask your manuals and datasheets</h2>
              <p>Answers come only from the listed documents. Each highlighted number opens the passage it is based on.</p>
              <ul>
                {EXAMPLES.map((example) => (
                  <li key={example}>
                    <button type="button" onClick={() => ask(example)}>
                      {example}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {entries.map((entry) => (
            <Entry
              key={entry.id}
              entry={entry}
              selected={selected?.entryId === entry.id ? selected.source.n : null}
              onSelect={(source) => setSelected({ entryId: entry.id, source })}
            />
          ))}
          <div ref={end} />
        </div>
        <QuestionForm busy={busy} onAsk={ask} onStop={() => abort.current?.abort()} />
      </main>
      {selected && <SourcePanel source={selected.source} onClose={() => setSelected(null)} />}
    </div>
  );
}
