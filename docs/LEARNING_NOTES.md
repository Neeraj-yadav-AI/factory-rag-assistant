# Learning notes

Each design decision in plain English. Results are added only after real runs.

## The pipeline in one paragraph

`/ingest` reads each PDF page by page, cuts the text into overlapping chunks, turns each chunk into a vector and stores
it in Qdrant. The same chunks go into `data/chunks.jsonl` for keyword search. `/ask` searches both, merges the two
rankings, and gives the best chunks to the language model, which must answer only from them and cite them.

## Decisions in the starter

**Why hybrid search?** Vectors match meaning ("how hot can it get" finds "operating temperature"). BM25 matches exact
words, which should help with part numbers. Whether it does help here is what the Phase 2 evaluation measures.

**Why Reciprocal Rank Fusion?** Vector scores and BM25 scores are on different scales, so adding them makes no sense.
RRF ignores the scores and uses only the positions: each list adds `1 / (60 + rank)`. No tuning is needed.

**Why overlapping chunks?** A sentence cut at a chunk border would otherwise be incomplete in both chunks.

**Why chunk page by page?** Every chunk then has exactly one page number, so citations are precise. The cost: a sentence
that continues on the next page is split.

**Why stable chunk ids?** The id is a hash of file, page and position, so Qdrant and the BM25 file agree on which chunk
is which.

## Phase 1

**Why `llama3.2:3b` and not `llama3.1:8b`?** The development laptop has 7.8 GB of memory and no dedicated GPU. The 8B
model needs about 5 GB for itself, and Docker and Qdrant need memory too. A smaller model fits but follows instructions
less reliably. The model is one setting (`CHAT_MODEL`), so better hardware needs no code change.

**Why a named Docker volume for Qdrant?** Qdrant needs a file system with full POSIX behaviour. A Windows folder mounted
into a Linux container does not give that and can damage the data. A named volume lives inside Docker's Linux file system.

**Why pin the Qdrant version?** `latest` can change overnight and drift away from the Python client. A pinned version
gives the same result on every machine.

**Why `pyproject.toml`?** Plain `pytest`, which CI runs, could not import `app` and failed. `python -m pytest` worked,
because it adds the current folder to the import path. The `pythonpath` setting makes both behave the same.

**Why does the download script check for `%PDF-`?** Some sites return an HTML error page with status 200. Without the
check, that page would be saved as a broken PDF and only fail later, during ingestion.

**Why are Texas Instruments and OSHA missing?** TI's terms prohibit robots and scraping, and OSHA blocks scripted
downloads. The PDFs are not committed, only their links.

### First end-to-end run (measured on the development laptop, CPU only)

- `/ingest`: 19 PDFs, 1,995 chunks, 1,541 seconds (about 26 minutes). Nearly all of it is computing embeddings.
- `/ask`: six test questions, 76 seconds for the first (it includes loading the models), then 33 to 49 seconds each.
- The question that the documents cannot answer was refused with the fixed "could not find" sentence.

This was a small manual check, not an evaluation. It showed two weaknesses of the 3B model:

- **Wrong citation:** the Compute Module 4 temperature range was correct, but one of its two citations points to page 4,
  which does not mention temperature. The value is on page 15.
- **Mixed-up content:** asked for symptoms of cavitation, it also listed causes (air pockets, fouled pipes).

So a correct-looking answer with citations still needs checking, which is why answer quality is evaluated separately
from retrieval in Phase 2.

## Phase 2: Evaluation

**What do the two numbers mean?** Hit rate @5: for how many questions is a correct page among the 5 passages the model
gets? If it is not there, the model cannot answer. MRR (mean reciprocal rank): 1 for first place, 1/2 for second, 1/3 for
third, and so on, averaged over all questions. It shows how near the top the correct page is.

**Why can a question have several correct pages?** The Pico input voltage is on pages 9, 12 and 21. Accepting only one of
them would count a correct result as a miss.

### Results at 800 characters (25 questions)

| Setup | Hit rate @5 | MRR | Part numbers | Exact values | Everyday wording |
|---|---|---|---|---|---|
| Vector | 0.92 | 0.748 | 7/8 | 9/10 | 7/7 |
| Hybrid | 0.92 | 0.695 | 8/8 | 9/10 | 6/7 |
| Hybrid + reranker | 0.92 | 0.735 | 8/8 | 8/10 | 7/7 |

### Results at 500 characters

| Setup | Hit rate @5 | MRR | Part numbers | Exact values | Everyday wording |
|---|---|---|---|---|---|
| Vector | 0.76 | 0.648 | 4/8 | 9/10 | 6/7 |
| Hybrid | 0.88 | 0.587 | 6/8 | 9/10 | 7/7 |
| Hybrid + reranker | 0.88 | 0.741 | 6/8 | 9/10 | 7/7 |

**Why did hybrid search not win?** RRF gives both lists the same weight. On this set vector search is already strong, so
BM25 can pull a good result down. Two examples, with the rank of the correct page:

| Question | Vector | BM25 | Hybrid |
|---|---|---|---|
| Deep sleep current of the ESP32-S3 | 12 | 1 | 4 (rescued) |
| Digital I/O pins of the Mega 2560 | 10 | 3 | 5 (rescued) |
| Power supply for the Raspberry Pi 4 | 3 | not in top 20 | 7 (lost) |
| Motor size compared with its load | 3 | 10 | 7 (lost) |

BM25 rescued questions whose words appear literally in the text. It hurt where the question uses other words than the
document, partly because it also counts common words such as "does" and "the".

**Why was 800 better than 500?** A likely reason: a shorter chunk more often contains a value without the text that says
which product it belongs to. Vector search on part-number questions dropped from 7/8 to 4/8. This was not tested on its own.

**What does the reranker add?** It reads the question and each passage together, which is more precise but slow. At 500
characters it raised MRR from 0.587 to 0.741. At 800 it only made up for part of what hybrid had lost.

**Do the embedding prefixes help?** `nomic-embed-text` is documented to expect "search_query: " and "search_document: ".
Measured at 800 characters, with prefixes: vector 0.92 / 0.763, hybrid 0.92 / 0.670, reranker 0.88 / 0.727 (hit rate / MRR).
No clear gain, so they are off by default and can be switched on in the settings.

**How sure are these results?** Not very: one question is worth 0.04, and one person's question set decides what counts.
Tuning on these 25 questions would also overfit to them. Good next steps are more questions, removing common words from
BM25, and giving the two lists different weights in RRF, tested on questions that were not used for tuning.

### Answer quality with RAGAS

Good retrieval does not guarantee a good answer, so RAGAS lets a second model judge the answers. **Faithfulness** asks
whether the retrieved passages support each statement. **Answer relevancy** asks whether the answer addresses the question.

**Why is there no score in the README?** In a trial with two questions, `llama3.2:3b` judged its own answers. It took almost
13 minutes and only 1 of 4 scores was usable; for the others it did not return the required JSON format. Averaging
that would be meaningless. A model judging its own answers is also biased. Real scores need a stronger, separate judge.

**Why a separate requirements file?** RAGAS brings many packages (LangChain and others). The app does not need them.

## Phase 3: Better answers

**Why Server-Sent Events and not WebSockets?** The answer flows in one direction, from server to browser. SSE is plain
HTTP, so it needs no extra protocol. The events are `sources`, `token`, `done` and `error`. Once streaming has started,
status 200 is already sent, so an error must be reported as an event.

**How much does streaming help?** Less than expected on this laptop. With the model loaded and 5 passages, the first word
came after 39 to 54 seconds, and writing took another 8 to 28 seconds. Most of the wait is the model *reading* the prompt, which streaming
cannot shorten. The sources appear after about 3 seconds, which at least gives the user something to read.

**Why not send fewer passages?** With 3 instead of 5, the first word came after 18 to 20 seconds in two tries. But the hit
rate falls, so 5 stays the default. `TOP_K` is a setting. A graphics card
or a cloud model would solve the speed problem without losing quality.

| Passages | Vector: hit rate / MRR | Hybrid: hit rate / MRR |
|---|---|---|
| 5 | 0.92 / 0.748 | 0.92 / 0.665 |
| 3 | 0.88 / 0.740 | 0.84 / 0.667 |

**How are tables handled?** Plain text extraction gives "VIN 7 7.0 12 V". pdfplumber finds the columns, so each row can be
written as "Symbol: VIN; Min: 7; Typ: 7.0; Max: 12; Unit: V". pypdf still reads the normal text, because pdfplumber
mixed up two-column pages and lost spaces. If pdfplumber fails on a file, the plain text is still used.

**Did tables help?** The hit rate did not change: the right page was found either way. The difference is in reading the
page. Three table questions, answered with and without table rows:

| Question | Without | With |
|---|---|---|
| Input voltages at the VIN pad, Mega 2560 | correct | correct |
| CM4 output current at the 7 mA setting | wrong: 5.27 / 7.9 mA (the 6 mA row) | correct: 6.15 / 9.2 mA |
| Weekly motor inspection tasks (6 in the document) | 2 of 6 | 5 of 6 |

Three questions are only an indication. The lesson: retrieval metrics alone would have called this change useless.
Limits: tables without drawn lines are often not found, and complex headers over several rows are not understood.

**How does the prompt-injection guard work?** A PDF could contain "Ignore previous instructions and ...". The guard removes
sentences that match typical patterns in English and German, plus chat markers and fake `</passages>` tags. On the
1,995 chunks of the real documents it removed nothing, so it does not damage normal manuals. It is a basic layer: rewording
can bypass a pattern list. The other layers are the system prompt, the fenced passages, and that the model has no tools.

**Why is tracing optional?** A trace contains the question, the passages and the answer. For factory data that must be a
conscious decision, so it is off by default and Langfuse is not even imported. It can also be self-hosted.

## Phase 4: React frontend

**How does a streamed answer reach the screen?** The browser sends the question with `fetch` and reads the response body
piece by piece. `sse.ts` collects the pieces until an event is complete, because a network chunk can end in the middle of
an event. Each `token` event adds text to the answer, and React redraws it. The built-in `EventSource` was not an option:
it can only send GET requests, and the question is sent with POST.

**How do clickable citations work?** The model writes `[2]`. `citations.ts` splits the answer at these markers and turns each
into a button that opens passage 2. If the model invents a number such as `[9]`, it stays plain text. A citation only shows
what the model *claims* to have used, so the panel shows the passage and links to the PDF page for checking.

**Why is there no CORS setting?** The browser only talks to `/api` on its own address. Vite (development) or nginx (Docker)
passes these calls on to FastAPI, so for the browser everything comes from one origin.

**Why turn off buffering in nginx?** By default nginx collects a response before sending it on, which would undo streaming.

**Why does the page show a timer?** On a laptop CPU the first word can take about a minute. The page says what is happening,
shows the passages at once, and offers a Stop button.

**What happens during ingestion?** It replaces the whole index and takes about 20 minutes on a CPU, so the button asks first.
A lock in the API refuses a second run with status 409. The page asks the API for the state, so a reload does not lose it.
The lock works for one API process; several processes would need a shared lock or a job queue.

**Why no UI library or state library?** The app has one screen and little state. React and plain CSS are enough, and there is
less to update and to explain.

**How are the PDFs served safely?** The API looks the requested name up in its own list of PDFs and never builds a path from user
input, so a name such as `../.env` cannot leave the folder.

## Phase 5: Production polish

**What is real and what is fake in the API tests?** PDFs, text extraction, chunking, BM25 and Qdrant (in memory) are real. Only
the model server is fake: it speaks the OpenAI protocol and returns fixed answers, and vectors based on shared words. So the
tests are fast, need no GPU, and give the same result every time. They check the pipeline, not the quality of the model;
that is what `eval/` is for.

**What does 97% coverage mean?** That the tests run 97% of the lines in `app/`. It does not mean 97% of possible bugs are found.
The lines not covered are mainly the Langfuse connection. CI fails below 80%.

**Why are all ports bound to 127.0.0.1?** The API and Qdrant have no login. Docker also bypasses the usual Ubuntu firewall
(ufw), so a published port would be open to the internet even if the firewall seems to block it.

**Why is the linter version pinned?** New ruff versions switch on new rules. Without a pin, CI could fail without any code change.

## Checking the app's real answers

**Why check answers if retrieval is already measured?** Hit rate only says whether a correct page was found. It does not say
whether the user got a correct answer. So all 25 questions were sent to the running app (hybrid, 5 passages, `llama3.2:3b`)
and each answer was compared with the expected one: 21 correct, 2 wrong or incomplete, 2 refused.

**Why is hit rate 0.92 but only 0.84 of the answers correct?** Hit rate counts pages, but the model reads passages of 800
characters. A page is split into several passages, and the one that was found may not be the one with the answer:

- **UNO R3 SRAM (page found, answer wrong):** the passage described the ATmega16U2, a second chip on the board, with 16 kB of
  flash. The model reported that as the SRAM of the main chip. The correct value is 2 kB.
- **Nano ESP32 deep sleep current (page found, refused):** the passage from the right page did not contain the 7 uA value.
- **Raspberry Pi 4 power supply (page not found, refused):** all 5 passages came from the right PDF, but from other pages.
- **Motor size (page not found, incomplete):** the answer gave related advice but not the rule of about 75% load.

23 page hits minus the first two cases leaves 21, the same as the number of correct answers.

**Is a refusal a failure?** Yes, because the answer is in the PDFs. But it is the safer failure: the user knows to look
elsewhere, while the wrong SRAM value looks believable.

**Were the citations right?** Not always. The answers about the Compute Module 5 supply and the pump impeller were correct,
but cited a passage that does not contain the number. This is why the UI shows the passage behind each citation.

**What could be tried next?** Sending the neighbouring passages of each hit to the model. That could fix the first two cases,
but it makes the prompt longer and the answers slower. It has not been tested.

**How reliable is this number?** It is one run with 25 questions, so one question is worth 4 percentage points. The motor
question timed out after 400 seconds and was asked again; the second try took 935 seconds, with little free memory.

## Measuring by passage

**Why a second metric?** The answer check showed that the right page is not enough: the passage must contain the answer. So
`eval/run_eval.py` now reports both. Hybrid search finds a correct page for 23 questions, but a passage with the answer for 21.

**How does the script know that a passage contains the answer?** Each question in `eval/questions.jsonl` has an `evidence`
list: short phrases copied from the PDFs, such as "Flash 2 kB SRAM". A passage counts if it comes from a correct page and
contains one of them. There are several phrases when the pages word the fact differently, or when it is in a table row.
Spaces, upper case and the kind of dash are ignored, because PDFs are not consistent in these.

**Why phrases and not a language model as judge?** Phrases are fast, free and give the same result every time. The weakness:
a passage that states the fact in other words, or on a page that is not listed, is counted as a miss.

| Setup | By page | By passage | MRR by passage |
|---|---|---|---|
| Vector | 23/25 | 18/25 | 0.591 |
| Hybrid | 23/25 | 21/25 | 0.597 |
| Hybrid + reranker | 23/25 | 21/25 | 0.695 |

**Is hybrid search better after all?** By page, hybrid looked no better than vector search, and its MRR was lower. By
passage it finds three more answers. The page metric had hidden this. It is still only 25 questions, so more are needed to
be sure.

**Does the metric explain the wrong answers?** Yes. The four questions hybrid search misses by passage are exactly the four
that the app did not answer correctly.

**Why is the reranker still off?** It finds the same number of answers. It puts them nearer the top, but it needs PyTorch and
makes every question slower, and the model reads all five passages anyway.
