import assert from "node:assert/strict";
import { test } from "node:test";

import { splitCitations } from "./citations.ts";
import { SseParser } from "./sse.ts";

test("an event split over several chunks is read once it is complete", () => {
  const parser = new SseParser();
  assert.deepEqual(parser.push('event: token\nda'), []);
  assert.deepEqual(parser.push('ta: {"text":"85 °C\\n\\n"}\n'), []);
  assert.deepEqual(parser.push("\nevent: done\ndata: {}\n\n"), [
    { event: "token", data: { text: "85 °C\n\n" } },
    { event: "done", data: {} },
  ]);
});

test("citations become parts and unknown numbers stay text", () => {
  assert.deepEqual(splitCitations("5 V [1][9].", 5), [
    { type: "text", text: "5 V " },
    { type: "citation", n: 1 },
    { type: "text", text: "[9]" },
    { type: "text", text: "." },
  ]);
});
