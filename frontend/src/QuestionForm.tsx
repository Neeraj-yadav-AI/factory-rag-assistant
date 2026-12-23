import { useState, type FormEvent, type KeyboardEvent } from "react";

interface Props {
  busy: boolean;
  onAsk: (question: string) => void;
  onStop: () => void;
}

export function QuestionForm({ busy, onAsk, onStop }: Props) {
  const [text, setText] = useState("");
  const question = text.trim();
  const canAsk = !busy && question.length >= 3; // the API needs 3 to 1000 characters

  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (!canAsk) return;
    onAsk(question);
    setText("");
  }

  function onKeyDown(event: KeyboardEvent) {
    // isComposing: Enter also confirms a word in Japanese, Chinese and similar input methods
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <form className="question" onSubmit={submit}>
      <label htmlFor="question">Question</label>
      <div className="row">
        <textarea
          id="question"
          rows={2}
          maxLength={1000}
          value={text}
          placeholder="For example: which connector is the main power input?"
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onKeyDown}
        />
        {busy ? (
          <button type="button" className="secondary" onClick={onStop}>
            Stop
          </button>
        ) : (
          <button type="submit" className="primary" disabled={!canAsk}>
            Ask
          </button>
        )}
      </div>
      <p className="hint">Each question is answered on its own, without the earlier ones. Check important values in the source.</p>
    </form>
  );
}
