export type AnswerPart = { type: "text"; text: string } | { type: "citation"; n: number };

/**
 * Split an answer into text and citations like [2]. Numbers without a matching passage stay text,
 * because the model can invent them and a button that opens nothing would be misleading.
 */
export function splitCitations(answer: string, sourceCount: number): AnswerPart[] {
  return answer
    .split(/(\[\d+\])/)
    .filter((piece) => piece !== "")
    .map((piece) => {
      const n = Number(/^\[(\d+)\]$/.exec(piece)?.[1]);
      return n >= 1 && n <= sourceCount ? { type: "citation", n } : { type: "text", text: piece };
    });
}
