/** One parsed Server-Sent Event from /ask/stream. */
export interface ServerEvent {
  event: string;
  data: unknown;
}

/**
 * Turns network chunks into events. A chunk can end in the middle of an event,
 * so the unfinished rest stays in the buffer until more text arrives.
 *
 * The browser's EventSource is not used because it can only send GET requests.
 */
export class SseParser {
  private buffer = "";

  push(text: string): ServerEvent[] {
    this.buffer += text;
    const blocks = this.buffer.split("\n\n");
    this.buffer = blocks.pop() ?? "";
    return blocks.flatMap(parseBlock);
  }
}

function parseBlock(block: string): ServerEvent[] {
  let event = "message";
  let data = "";
  for (const line of block.split("\n")) {
    if (line.startsWith("event: ")) event = line.slice(7);
    else if (line.startsWith("data: ")) data += line.slice(6);
  }
  return data ? [{ event, data: JSON.parse(data) }] : [];
}
