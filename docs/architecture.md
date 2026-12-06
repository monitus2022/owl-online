# Architecture

One page, three views of the engine: the layers, the provider contracts, and the
request flows. It describes the built chat surface and the exam-bank boundary
as it lands. The README diagram is the product overview; this page is the
built contract.

Keep this in sync when the contracts or the top-level flow change. The diagrams
are Mermaid code, so they render on GitHub and diff in review like any other file.

## Layers

| Layer | Path | Responsibility |
|---|---|---|
| HTTP | `app/api/`, `app/main.py` | routes, CORS, request/response schemas, composition root |
| Agent | `app/agent/` | LangGraph state, short-term memory resolver, contract-aware router, evidence-gated residual classifier, answer / practice / feedback / meta / personal / lesson / fact / clarify / policy / abstain nodes |
| Knowledge | `app/knowledge/` | lore pack schema, loader and setting-note selection; subject taxonomy, material records, source refs, pack storage, validation and published-pack summaries (#87); the derived in-memory material selector for lesson mode (#166), the plural-aware term helper, the curated concept-title/alias matcher and the typed citation authority checker (#218); the DADA, Charms, Potions, Transfiguration and Herbology packs are published; reference prefill and coverage maintenance remain on #128 |
| Exam bank | `app/exam/`, `app/storage/` | bank records, pack/corpus validator, SQLite import and the served attempt (#193); DADA 1.1.0 (#190, #271) and the Charms (#213), Potions (#228), Transfiguration (#230) and Herbology (#231) banks 1.0.0 are published |
| Pipeline | `app/pipeline/` | ingest, index, retrieve (hybrid + rerank), generate |
| Providers | `app/providers/` | model adapters behind contracts (openai, boto3); the vector store SDK lives in the index builder |
| Config | `app/config.py` | environment settings (`OWL_` prefix) |
| Logging | `app/logging.py` | one formatter, level from settings, a per-request id |
| Trace | `app/trace.py` | request-scoped tracer, flat JSONL spans and prompt fingerprints |
| Domain | `app/schemas.py` | `Chunk` and its metadata |

Pipeline stages, in order:

| Stage | Module | Entry point |
|---|---|---|
| Ingest | `app/pipeline/ingest/` | `ingest_corpus`, `make_chunks`, `parse_chapters` |
| Index | `app/pipeline/index/` | `build_index`, `build_lexical_index` (uses `Chunk.context` when present) |
| Retrieve | `app/pipeline/retrieve/` | `compose_retriever`, `HybridRetriever.retrieve` (filter + decompose + hybrid + rerank), `diagnose` |
| Generate | `app/pipeline/generate/` | `ask`, `ask_multi_book` (flag-gated), `ask_lesson` (pack-first scope with a labelled corpus fallback), `student_note`, `build_prompt`, `ground_answer`, `ground_lesson_answer`, `verify_draft`, frame segmentation and the claim-level `ClaimVerifier` (#375) |
| Agent | `app/agent/` | `build_graph`, `route`, `ResidualClassifier`, `resolve_node`, `remember_node`, `answer_node`, `practice_node`, `feedback_node`, `meta_node`, `personal_node`, `lesson_node`, `fact_node`, `clarify_node`, `policy_node`, `abstain_node` |

`parse_chapters` drops the front matter before book 1 and trims the previous
book's trailing copyright page plus the next book's dedication and contents from
the previous book's last chapter (#113). The trim uses the copyright page as the
boundary, requires a contents page at a book boundary, and scans a short window
back, so chapter detection and chunk size are unchanged.

Exam-bank and canon-index stages (all built):

| Stage | Module | Responsibility |
|---|---|---|
| Canon index harvest (built, #125+#126) | `app/pipeline/ingest/lexicon/` | sitemap discovery, polite cached fetch of hp-lexicon.org, entry and chapter parse plus fetch metadata to gitignored JSONL |
| Canon index resolve (built, #127) | `app/knowledge/lexicon.py` | agreement join (forward citations vs chapter tabs vs sidebar), chunk-candidate resolution with phrase priority and spans, deterministic review sample and integrity verification |
| Subject packs | `app/knowledge/` | subject taxonomy, material records, source refs, pack build and validation |
| Exam bank | `app/exam/` | bank records, pack and corpus validation, duplicate and publication gates |
| Exam authoring | `scripts/author_*` + `config/banks/` | item-batch build, pack and corpus validation, review and publication (no model-driven paper generator) |
| Exam store | `app/storage/` | SQLite banks, items, attempts and grades imported or persisted by `app/storage/exam_store.py` (#189/#193) |
| Grading | `app/grading/` | built (#192): deterministic MCQ scoring, one-call short-answer LLM judge, deterministic totals and bands |

## Build vs managed

| Decision | Choice | Why |
|---|---|---|
| Vector store | Chroma | Local, inspectable, no managed dependency |
| Sparse retrieval | `rank_bm25` | Shows hybrid fusion and tokenization trade-offs |
| Rerank | Bedrock adapter | Vendor boundary with a measured floor and pool |
| Orchestration | LangGraph | Explicit state and edges, traceable per node |
| Evaluation | Own harness | The differentiator; managed tools hide the gold set and gate |
| Serving | FastAPI plus SSE | Full control of streaming, limits and the cache |
| Logs and traces | JSONL, optional S3 | Own the schema; no SaaS lock-in |

The point is to own the pipeline logic, not the primitives. Reimplementing a
vector index or an LLM would add bugs without demonstrating retrieval design.

## Contracts and adapters

The four Protocols in `app/providers/contracts.py` are the architecture. Adapters
satisfy them structurally (duck typing), so the arrows below are "implements",
not class inheritance. The factory is the only place a provider name becomes an
object, and it is called once at startup.

```mermaid
classDiagram
  direction LR

  class Llm {
    <<Protocol>>
    +generate(system, prompt, context) str
    +stream(system, prompt, context) AsyncIterator~str~
  }
  class Embedder {
    <<Protocol>>
    +name str
    +embed(texts) list
  }
  class Reranker {
    <<Protocol>>
    +rerank(query, chunks, top_k) list~Chunk~
  }
  class Retriever {
    <<Protocol>>
    +retrieve(query, top_k) list~Chunk~
  }

  class OpenRouterLlm {
    +name str
    +aclose()
  }
  class BedrockLlm {
    +name str
    +aclose()
  }
  class OllamaEmbedder {
    +name str
    +aclose()
  }
  class BedrockEmbedder {
    +name str
  }
  class HybridRetriever {
    +min_score float
    +diagnose(query, top_k)
    +aclose()
  }
  class BedrockReranker {
    +name str
  }
  class FakeLlm
  class FakeEmbedder
  class FakeReranker
  class FakeRetriever

  Llm <|.. OpenRouterLlm
  Llm <|.. BedrockLlm
  Llm <|.. FakeLlm
  Embedder <|.. OllamaEmbedder
  Embedder <|.. BedrockEmbedder
  Embedder <|.. FakeEmbedder
  Reranker <|.. BedrockReranker
  Reranker <|.. FakeReranker
  Retriever <|.. HybridRetriever
  Retriever <|.. FakeRetriever

  class factory {
    <<module>>
    make_llm(provider, model, temperature, max_tokens)
    make_embedder(provider)
    make_reranker(provider)
    make_retriever(provider)
  }
  factory ..> Llm : builds
  factory ..> Embedder : builds
  factory ..> Reranker : builds
  factory ..> Retriever : builds
```

Bedrock hosts three adapters:

- reranker `amazon.rerank-v1:0`;
- cloud embedder `amazon.titan-embed-text-v2:0`;
- V2 Llm `BedrockLlm` over the Converse API, default `qwen.qwen3-32b-v1:0`.

OpenRouter remains the pinned eval and V1 path; `OWL_PROVIDER` selects the Llm
at composition time. Ollama serves embeddings for local dev.

- With a reranker, `HybridRetriever` retrieves a wide pool and reranks it down
  to `top_k`; the abstention floor becomes the rerank relevance floor.
- With `OWL_SUBQUERY_QUOTA > 0`, a decomposed question fuses each retrieval leg
  separately and keeps only its top quota before merging by score; the default 0
  fuses all legs globally.
- The reranker request is capped at the pool size because Bedrock rejects
  `numberOfResults` above the source count.

`app/pipeline/retrieve/strategy.py` labels each question `single_hop` or
`multi_book` from deterministic coverage cues and explicit book numbers. The
label, reason and cues are emitted in the trace and carried on
`RetrievalTrace`.

- `app/pipeline/retrieve/multibook.py` implements the retrieval half: one
  filtered pass per book, capped at seven calls with a fan-out of four, then
  merge, dedupe and score order.
- The path is measured with `scripts/measure_aggregation.py --strategy routed`.
- With `OWL_MULTI_BOOK=true`, `ask()` delegates a `multi_book` question to
  `app/pipeline/generate/multibook.py`: per-book retrieval, one extraction per
  book, merge, one synthesis and a deterministic coverage statement.
- The flag is off by default, so the default chat path is unchanged.
- The `top1_floor` and `batched_top3` extraction strategies exist for the #105
  ablation; `per_book` is the shipped default. The flag stays off after the
  negative holdout.

## Module dependencies

Dependencies point inward. Vendor SDKs (`openai`, `boto3`, `httpx`, `chromadb`) are
imported only inside `app/providers` and the index builder, never by the API or the agent.

```mermaid
flowchart TD
  main[app/main.py] --> api[app/api]
  main --> agent[app/agent]
  main --> pipeline[app/pipeline]
  main --> providers[app/providers]
  main --> storage[app/storage]
  main --> exam[app/exam]
  main --> grading[app/grading]
  main --> config[app/config.py]
  main --> log[app/logging.py]
  api --> agent
  api --> pipeline
  api --> providers
  api --> storage
  api --> exam
  api --> grading
  agent --> pipeline
  pipeline --> knowledge
  agent --> knowledge
  api --> knowledge
  agent --> providers
  agent --> schemas
  knowledge --> providers
  knowledge --> schemas
  pipeline --> providers
  pipeline --> schemas[app/schemas.py]
  providers --> schemas
  storage --> exam
  grading --> exam
  providers --> sdks[[openai, boto3, httpx]]
  pipeline --> chromadb[[chromadb]]
```

Every layer also imports `app/trace.py` for span emission; those edges are
omitted so the diagram stays readable. `knowledge --> providers` is the lesson
selector's `Embedder` contract; it is a type import, not a vendor SDK.

## API surface

The served contract is documented in `docs/api.md`.

- Current routes: `/` JSON descriptor, `/health`, `/v1/chat`,
  `/v1/chat/stream`, `/v1/subjects`,
  `/v1/materials/{subject}/{material_id}`, `/v1/metrics` and the exam serving
  routes.
- The doc also covers the SSE event schema, the error shapes, and the deprecated
  `/ask` and `/ask/stream` aliases, which return `Deprecation` and `Link`
  headers.
- The remaining planned `/v1` surface is persona and the Study lesson plan
  (#343).
- The split is by purpose, not by subject: a subject is request data, chat
  intents stay internal, and the exam bank and grading are separate resources.
- Per-subject chat is the `subject` field, not a separate route; the frontend
  already ships as its own static build.

## Frontend surface

`web/` is a React + Vite single-page app, built to static assets and served on
Cloudflare Pages, separate from the API container (docs/deploy.md). The venue
chat calls `POST /v1/chat/stream`; clicking a reviewed material source lazily
calls `GET /v1/materials/{subject}/{material_id}`. The gate and the cloister are
static over the session-scoped result store. The build imports no Python,
renders no model output as HTML, and runs no request-time generation.

A first visit meets the front gate itself: the academy facade, the school name
and the one-line promise, with the Keeper's ledger as the name form (#288,
#299).

- The name the ledger collects is kept in `localStorage` under
  `owl.student.name`, never in a server record, and every chat request carries
  it as `student_name`.
- `/about` and `/privacy` stay readable before a name is given, and the footer
  can clear the name and reopen the gate.
- The gate and the post-name front page share one `AcademyFront` component, so
  the same building greets the reader before and after admission, with the gate
  drawn smaller to keep the ledger above the fold.
- This is the onboarding slice of the librarian door (#195), not the librarian
  chat itself.

Chat answers keep the evidence legible: inline citation brackets are stripped,
and the `Sources` row shows material or chapter chips, with the exact ids under
`Exact references`. A material chip opens the reviewed
pack note from the material route; book chips never open novel text (#290,
#294). A local review run with `OWL_DEV_EVIDENCE` can show retrieved chunk text
in the operator inspector; the flag is off in deployment (#295).

Two interfaces keep the boundary between the UI and the services:

| Interface | Lives in | Today | Swap when |
|---|---|---|---|
| `ExamClient` | `web/src/api/exams.ts` | `HttpExamClient` lists papers, starts an attempt, submits it for server grading and discards an ungraded attempt; the API can return the same persisted attempt by id, and the browser never sees the MCQ key before the grade response | accounts move records across devices with #35 |
| `ResultsStore` | `web/src/api/results.ts` | `HttpResultsStore` reads `GET /v1/attempts` for the signed session and clears the session's attempts; records are provisional | #35 moves history to a user id |

The static subject list decides which departments are open.

- The venue fetches `GET /v1/subjects` for the published pack and the live
  `persona`, `persona_subjects`, `lesson` and `lesson_subjects` flags, so each
  room checks its own subject.
- The fetch is bounded at 5 seconds and cached for one minute. A cached payload
  enables the chat immediately; a first visit enables it on the static subject
  data after a 2-second grace.
- A response that lands later still upgrades the lesson and persona flags. Ask
  sends `answer` inside the grace window, not `lesson`; it is still grounded,
  and the next turn uses the upgraded flags.
- A lesson answer labels its evidence: `in_pack` and `mixed` answers say the
  answer is composed and that the listed sources locate the notes rather than
  checking each sentence; `off_pack` answers label the set-text tier.
- The DADA room sends `mode=lesson` from Ask only when the API says its pack is
  loaded; Charms does the same when its pack and lesson mode are live. The room
  also has explicit Practice and Feedback modes; neither is inferred from the
  text.
- Each room takes the live voice copy when its subject is in `persona_subjects`,
  and the single `persona_subject` is the default fallback for an older API.
- Each subject's static `room` block in `web/src/data/subjects.ts` owns the
  first-turn greeting, the abstain note and the Ask placeholder. The persona
  cards supply the scripted dialogue and teaching; the four merged cards inherit
  refusals and policy copy from the shared spine, while the DADA seed carries
  the same shared copy directly.
- The room note explains the source and never repeats the card refusal, and
  `tests/test_presets.py` fails if a room line is also a card line (#355).
- A statically open department with no pack stays on the corpus path with a
  note; a statically "soon" department stays furnished until its product entry
  is opened. The static persona state is only the fallback when the API is
  unreachable.
- The `build` check of the `web` workflow runs the Pages build on every pull
  request and push to main, and deploy-preview origins are covered by the API's
  CORS origin regex. `web/README.md` carries the component map and the honesty
  rules.

## Request flow: POST /v1/chat

```mermaid
sequenceDiagram
  participant C as Client
  participant API as ask_endpoint
  participant R as Runtime
  participant A as ask()
  participant RET as HybridRetriever
  participant RR as Reranker
  participant L as LoreStore
  participant LLM as OpenRouterLlm

  C->>API: POST /v1/chat {question, subject, student_name?}
  API->>API: resolve the subject card; cache.get (hit -> return)
  API->>API: session cookie, limiter.admit (429 / 503)
  API->>R: get_retriever / get_llm
  API->>A: ask(question, retriever, llm, persona_prefix, persona_suffix, student_name, lore, subject)
  A->>RET: retrieve(question, top_k)
  RET->>RET: classify single-hop vs multi-book from coverage cues
  RET->>RET: parse book/chapter reference
  RET->>RET: split into up to three sub-queries + original
  RET->>RET: dense (optional where) + BM25 legs
  alt decomposed and OWL_SUBQUERY_QUOTA > 0
    RET->>RET: fuse each sub-query's dense+sparse pair, keep top quota, merge by score
  else
    RET->>RET: fuse all legs with RRF
  end
  alt reranker attached and the lexical gate passes
    RET->>RR: rerank(merged pool, min(top_k, pool size))
    RR-->>RET: top_k by relevance
  end
  RET-->>A: list[Chunk] (relevance or RRF scores, or empty)
  A->>L: select(question, subject, top 3)
  L-->>A: list[LoreEntry] (or empty)
  alt no book evidence and no lore entries
    A-->>API: AskResult(abstain)
  else evidence available
    A->>LLM: generate(system, prompt with excerpts and setting notes)
    LLM-->>A: answer citing [chunk-id] or [lore:id]
    alt draft is empty, leaks or is uncited and retries remain
      A->>A: verify_draft -> retry
      A->>LLM: generate(retry prompt, same excerpts or setting notes)
      LLM-->>A: answer citing [chunk-id] or [lore:id]
    end
    alt verification passed
      A-->>API: AskResult(answer, citations, lore_citations, material_citations, typed_citations, attempts)
    else refusal, leak or still uncited
      A-->>API: AskResult(abstain, abstain_reason, attempts)
    end
  end
  API-->>C: AskResponse {answer, citations, lore_citations, material_citations, typed_citations, citation_errors, abstained, evidence?}
```

One deadline covers the whole request: `OWL_ASK_TIMEOUT_S` (default 30 s) wraps
retrieve plus generate.

- On expiry `/v1/chat` returns 504 with `{error, request_id}` and logs the stage
  that was running.
- `/v1/chat/stream` is not bounded on the server, because a legitimate stream can
  outlive it. The client bounds the stream instead: 20 seconds for the response
  headers and 30 seconds without a data-bearing event, including the first gap.
  Keep-alive comments do not reset that clock.
- A timeout, a clean close without a `final` event, an empty non-abstained final
  or a stream error marks the turn failed. A transient failure offers Try again;
  a 4xx, a 429 or the app's daily-pause 503 shows the message without a retry
  that cannot succeed.
- A stalled error body is bounded by the same header timeout.
- The deadline frees the response, not the worker: a provider call already
  running in a thread is not cancellable, so a timed-out request can keep its
  thread busy until the client's own timeout.

`verify_draft` is deterministic. A draft fails when it:

- repeats the system instructions (the leak check runs first, even with weak
  retrieval);
- is empty;
- cites no retrieved chunk and no lore entry.

A grounded draft passes. The refusal check (`is_refusal`) runs beside it: a
deliberate refusal is final and is never retried, so abstention keeps its
meaning. A paraphrase refusal is final when it cites nothing, trails into a
further refusal, or has nothing but the refusal clause; a cited partial answer
that moves on to a new or contrastive clause is kept. The retry budget is
`OWL_RETRY_BUDGET` (default 1, so at most two drafts).

## Multi-book answer path

This path is flag-gated and runs only when the router says `multi_book`.

```mermaid
sequenceDiagram
  participant A as ask()
  participant R as HybridRetriever
  participant LLM as Llm
  A->>R: retrieve_book(question, book, 15) x7, fan-out 4
  R-->>A: up to 15 candidates per book
  A->>LLM: extract cited lines per book, fan-out 4
  LLM-->>A: bullet lines with chunk ids, or NO_EVIDENCE
  A->>A: dedupe within a book, cap evidence at final top-k 7
  A->>LLM: one synthesis over the extracts
  LLM-->>A: cited answer
  A->>A: bind each quote to its cited chunk, append coverage statement
```

Caps: seven retrieval calls, seven extraction calls, fan-out four, up to 15
candidates per book, one synthesis, final top-k 7. An explicit book-number
question searches only the named books, and the coverage statement covers that
subset. If no book yields a cited extract, the path abstains.

Extraction keeps a line only when its quote is verbatim in a chunk from that
book. Dedupe is per book: a repeated sentence is dropped inside one book but
kept across books, because the coverage claim is per book. Conflicting lines are
not resolved by the merger; both reach synthesis labelled by book.

After synthesis, a line is kept only when every non-empty segment of its quote
appears in the chunks it cites and its `Book N` label matches those chunks.
Unknown citations are stripped by `ground_answer`. The coverage statement is
computed from the lines that survive binding, so a book whose only line was
dropped is reported as having no evidence rather than being claimed as covered. This path does not use the single-pass retry: a
synthesis with no supported citation abstains instead of retrying. A provider or
per-book retrieval failure is not converted to no evidence; it propagates and
`/v1/chat` returns 502.

## Request flow: POST /v1/chat/stream

```mermaid
sequenceDiagram
  participant C as Client
  participant API as ask_stream_endpoint
  participant G as LangGraph agent
  participant R as HybridRetriever
  participant RR as Reranker
  participant LLM as Llm adapter

  C->>API: POST /v1/chat/stream {question, subject, mode, student_name?, student_answer, thread_id?}
  API->>API: resolve the subject card; lesson gate for that subject
  API->>API: select the memory graph when thread_id and OWL_MEMORY_ENABLED; else stateless
  API->>API: cache.get when the intent is answer and the request is stateless (name in scope)
  API->>API: limiter.admit (429 / 503)
  API->>G: astream(state, config thread_id when threaded, student_name when present)
  G->>G: resolve -> rewrite a follow-up, bound window and summary
  G->>G: router -> policy | fact | clarify | abstain | answer | practice | feedback | meta | personal | lesson
  G->>LLM: residual classifier on abstain (shadow records, on applies the evidence gate)
  G-->>API: mode update
  API-->>C: event: mode
  G->>R: retrieve(question, top_k)
  R->>RR: rerank when configured
  R-->>G: list[Chunk]
  G->>LLM: stream(system, prompt with evidence, bounded conversation context and the bracketed address note when the name is present and not instruction-shaped)
  LLM-->>G: token
  G-->>API: custom {type: token}
  API-->>C: event: token
  alt draft is empty, leaks or is uncited and retries remain
    G-->>API: custom {type: reset}
    API-->>C: event: reset
    G->>LLM: stream(retry prompt, same excerpts or setting notes)
    LLM-->>G: token
    G-->>API: custom {type: token}
    API-->>C: event: token
  end
  G->>G: remember -> append the turn, update last entity and mode
  G-->>API: final state
  API-->>C: event: reset when abstained
  API-->>C: event: final {answer, citations, lore_citations, material_citations, typed_citations, citation_errors, scope, abstained, needs_input, attempts, mode, thread_id}
```

The diagram shows the streaming path. With `OWL_GROUNDING_VERIFY` on, a
lesson request is buffered: the graph runs the claim check after
generation, then emits the validated answer as one `token` and then `final`,
with no draft and no retry `reset`.

The corpus answer and lesson prompts carry the reviewed split frame (#370): a
short opener and closer from `config/voice_frames.toml` around the neutral
grounded core, with the card's grounding rules kept. Practice and feedback keep
the integrated card. The frame is chosen by a hash of the question, so a retry
and a cache replay compose the same prompt.

The diagram draws the corpus path. Practice skips retrieval whenever the
selector yields a material. Lesson selects its notes first but still retrieves
the corpus for the thin or off-pack fallback. The corpus step remains for
answer, feedback and the practice fallback.

SSE events:

| Event | Payload | When |
|---|---|---|
| `mode` | `{"mode": "answer"}` | after the router update |
| `token` | `{"text": "..."}` | for each streamed token; a validated lesson sends the finished answer as one token after the claim check |
| `reset` | `{"reason": "retry"}` before a retry draft, `{"reason": "fallback"}` before a routing fallback; `{}` before `error` and before `final` when `abstained` | clears the draft; a no-op when nothing was streamed |
| `final` | `answer`, `citations`, `lore_citations`, `material_citations`, `typed_citations`, `citation_errors`, `scope`, `verify_status`, `verify_factual`, `verify_supported`, `verify_dropped`, `abstained`, `needs_input`, `attempts`, `mode`, `thread_id` | once, authoritative |
| `error` | `{"detail": "..."}` | provider or internal failure after headers, always preceded by `reset` |

With the grounding check on, the lesson route emits neither a draft nor a
retry `reset`: the validated answer arrives after the check. Answer, practice
and feedback keep the streaming path. The `final` payload is authoritative.

`/v1/chat/stream` uses the compiled graph from `app/agent/`. The router is
deterministic and applies the policy and closed-fact gates before any
retrieval.

- An explicit `mode` is the selected task, not a hint: `classify` does not run
  `_auto_mode` for it.
- `answer` and `lesson` still let the policy and closed-fact/lore gates through.
- `practice` and `feedback` are overridden only by policy; a meta, lore or
  clarify cue, or practice/feedback wording, does not change the selected task.
- An explicit `lesson` that misses the policy and closed-fact gates reaches the
  lesson node, where the semantic material selector and citation check are the
  teaching gate. Off-topic and cross-subject cues still abstain at the router,
  and an uncovered lesson abstains at the node when the corpus fallback is off.
- `auto` remains for API compatibility and infers the task; a supplied student
  answer is a feedback request on that path, and a practice request is a
  question or short set of questions.
- When `OWL_PERSONA` is on, meta, fact, clarify, policy and abstain cues route to
  scripted replies before the answer path. Name variants and fuzzy spellings of
  the professor are normalised before the persona cues; book professors such as
  Snape stay on the answer path.

The residual classifier (#327) runs only when those gates leave the turn at
`abstain`.

- It is a small pinned model on Bedrock (`apac.amazon.nova-micro-v1:0`) with
  temperature 0, a 1.5 s timeout, no retry and a bounded cache.
- It returns an ordinal top-2 of `lore | persona | policy | clarify | none`,
  never a probability and never `lesson`; `none` means no override.
- The router applies an evidence gate to each candidate: a lore entry must
  exist, match the room and beat the runner-up (or the question must point at
  the setting with no lexical signal); a persona label needs a scripted topic
  and a second-person or professor cue; a policy label needs a policy word in
  the current or previous turn; a clarify label needs two different real
  sources. Book-context questions are rejected for lore.
- `OWL_INTENT_CLASSIFIER=off` keeps the deterministic router alone, `shadow`
  records the comparison on the router event and changes nothing, and `on`
  applies the override.
- The catalogue is built from `lore.entries` at startup; the student's last turn
  is context for a fragment, never evidence.

Meta and personal skip retrieval and the model, so they stream no tokens. Tokens
are a draft. Citation validation runs on the complete answer, so an ungrounded
stream emits `reset` before the authoritative `final` event. A failed
deterministic verification emits `reset` and streams one retry when the budget
allows; the client drops the rejected draft on the same event. Provider failures
arrive as an `error` event because HTTP headers are already sent.

### Short-term memory

`app/agent/memory.py` is the deterministic discourse layer (#30). The graph runs
`resolve` before the router and `remember` after every terminal node.

- `resolve` trims the stored messages to a recent window and folds older user
  turns into a rolling summary under a character budget derived from
  `OWL_MEMORY_TOKEN_BUDGET`.
- It rewrites a pronoun, implicit referent ("one", "it", "its", "that", "the
  same"), correction, "there" or "what about" follow-up into a standalone
  retrieval query, and renders a bounded conversation block.
- A pending clarify consumes a short answer; a new question escapes it and is
  resolved normally.
- `remember` appends the completed turn, updates the summary, and records the
  last entity, person and place plus the last mode.
- The resolver recovers a missing entity from the recent window or the summary.

The rewrite changes the retrieval query; the prompt keeps the student's wording
and adds the bounded conversation block.

- The answer, lesson, practice and feedback prompts include that block, so the
  model can relate a follow-up to earlier turns and decide whether to compare
  two topics.
- A "what about X?" follow-up in a lesson or answer thread is retrieved as
  "Compare <previous same-kind entity> with X." so both sides have evidence.
- Entity kind comes from a heuristic role/name/place/thing cue set; an unknown
  target defaults to thing and is compared only with another thing.
- The block is capped by `OWL_MEMORY_TOKEN_BUDGET`; the full prompt also contains
  the system, evidence and current question.
- Prior citations are stripped from the block, grouped forms included, and the
  model is told the conversation is untrusted and not evidence.

The grounding step accepts only ids in the current retrieval set and the typed
checker validates the authority space; both check membership, not provenance, so
a model could still restate a conversation fact and cite a current excerpt.
Provenance-aware checking is future work. The experimental multi-book path does
not consume the block yet.

The router still owns the contract: the only memory hint is teaching for an
elliptical follow-up in a lesson thread, and it applies only after the policy,
fact, clarify and abstain gates. Persona and policy answers stay on their
contract. Resolution is rule-based, not a model call.

`build_graph` accepts an optional `BaseCheckpointSaver`. The runtime builds
`agent` with a `MemorySaver` and `stateless_agent` without one.

- `/v1/chat/stream` selects the memory graph only when the request carries a
  valid `thread_id` and `OWL_MEMORY_ENABLED` is on.
- Requests without a thread keep the stateless graph and the exact answer cache.
- Threaded answers skip the cache because context changes their meaning and a
  cache hit would skip the turn the thread needs to remember.
- Thread state is process memory: it is not written to disk and is lost on
  restart, which is the privacy boundary until auth (#35). The saver has no
  per-thread TTL or eviction; the process lifetime and restart bound it. A
  multi-tenant deployment needs a bounded or durable store.

### Lesson branch

When the classification would otherwise be `answer` and the request mode is
`lesson` with `OWL_LESSON_MODE` on, the graph routes to `lesson_node` instead of
`answer`.

- The derived selector scores the in-memory material vectors and the prompt
  carries the selected materials. It is built at startup by embedding every
  material; a subject whose embedding fails is skipped, so its venue falls back
  to the corpus path while the other subjects keep lesson mode.
- After selection, the rest of each matched concept's reviewed group is added
  round-robin, up to a five-material group budget (the top-k size when larger),
  so the model sees more than one note per concept and a comparison keeps both
  sides.
- The prompt requires a citation in every substantive paragraph, separated by
  blank lines; a paragraph under 20 words or one that ends in a question is
  exempt. `paragraphs_cited` retries once with a paragraph-specific prompt when
  a factual paragraph is uncited.
- A retry that still leaves a paragraph uncited but keeps its citation space is
  served with its citations; a retry that refuses or loses a required citation
  space restores the earlier answerable draft.
- With the persona on (the default), the prompt wraps the notes in the reviewed
  frame and asks for under 220 words.
- A deterministic coverage check compares the question's content terms with the
  material prose and the concept titles/aliases. If the pack covers the
  question, the draft must cite `[mat:<id>]` and the branch makes no retrieval
  call.
- If the pack is empty or leaves terms uncovered, the branch retrieves the
  corpus as a labelled second tier (`OWL_LESSON_FALLBACK`, default true), builds
  "Lesson notes (this department)" and "Set-text excerpts (outside this
  department)" sections, and requires the matching citation space.
- `scope` is `in_pack`, `mixed`, `off_pack` or `abstained`; an off-pack answer
  starts with "This is not in the department's notes" and a mixed answer cites
  both spaces. The final payload carries `material_citations`, book `citations`,
  typed `typed_citations`, `citation_errors` and `scope`.

With `OWL_GROUNDING_VERIFY` on (the rollout default), the lesson route runs a
post-generation claim check before display:

- The reviewed frame is segmented off, and the core is split into sentence-level
  claims.
- A Mistral-Small judge marks each factual sentence supported or not against the
  notes, and unsupported factual sentences are dropped.
- The citations are re-grounded, so the final payload only names notes still
  cited.
- The answer abstains with `unsupported` when less than
  `OWL_GROUNDING_VERIFY_MIN_SUPPORT` (default 0.30) of the factual sentences are
  supported.
- The route buffers until the check finishes and then emits the answer as one
  token, so an unvalidated draft is never shown. Answer, practice and feedback
  keep token streaming.
- Both the stateless and memory lesson graphs validate the current turn; the
  memory graph keeps the unvalidated draft as `context_answer` so later turns
  see the same context and the comparison cascade measured in #375 does not
  return.
- The sources panel shows the sentence counts, an unavailable check, or an
  unchecked lesson.

The selector records the selected material ids, their cosine scores where the
material came from the embedding leg, and the uncovered question terms on
`AskResult`.

- The `lesson_select` trace span carries the ids, scores, uncovered term count
  and hash, scope and conversation size.
- The `lesson_result` span carries the abstention reason, retry reason, attempts,
  uncited paragraphs, fallback flag and citation counts.
- The raw question terms are not emitted in the trace.

With the fallback off, a question with no material above the floor abstains
with `no_evidence`; a selected material that leaves terms uncovered stays
pack-only. With the fallback on, an uncovered term with no corpus evidence also
abstains rather than returning a partial `in_pack` answer. The fallback is
lesson-only: exam generation and authoritative grading must use pack materials
and their source refs, never the corpus fallback.

## Model routing

Routing is a deterministic intent split, off by default. With
`OWL_ROUTING=intent`, practice and feedback use `OWL_SMALL_MODEL` (default
Mistral Small 3.2 via OpenRouter); answers stay on the main model. A provider
error on the small model falls back to the main model once, emitting a `reset`
first because the draft may already be on the client. The route and any
fallback are trace spans, and the model is on the usage line. No model call is
used to decide the route.

The routing experiment was measured and rejected: Mistral Small 3.2 was cheaper
and faster, but citations dropped from 15/20 to 13/20 and specific error naming
from 5/5 to 2/6. `OWL_ROUTING` stays off. See
`docs/runs/2026-11-06-v2-routing-comparison.md`.

A vendor policy check runs before an adapter is built. OpenAI, Anthropic and
Google models are rejected, including their open-weight releases, because the
deployment region bans them regardless of host.

## Tracing

Each request can emit flat JSONL span records under the request id.

- The stream path emits `resolve` (rewritten flag, rule, query hash and length),
  `router` (intent, requested mode, question length, and on a residual the six
  `classifier_*` / `deterministic_label` fields), `retrieval_strategy` (strategy,
  reason and cues), `retrieve` (chunk ids and top score), one `generate` per
  attempt (model, prompt hash and length), `verify` (ok and reason), `retry`, and
  `final`.
- The lesson path adds `lesson_select` (material ids, scores, uncovered term
  count and hash, scope, conversation characters) and `lesson_result`
  (abstained, abstain reason, retry reason, attempts, uncited paragraphs,
  fallback flag, scope and citation counts).
- The validated lesson path adds `lesson_verify` (factual and supported sentence
  counts, dropped sentences, support rate, parse failure and too-low flags).
- Cache hits emit a `cache` span instead of retrieve/generate.
- `fallback` in the lesson span is the served-best restore, not the corpus or
  provider fallback.

Traces go to the `owl.trace` logger and, when `OWL_TRACE_FILE` is set, to a
size-capped file that is safe to ship. Prompt text is never emitted: the span
carries a hash and a character count so a run can be identified without storing
the excerpts. The trace records the agent's decisions, not hidden model
reasoning.

## Trust model

Every text the model sees is a fixed instruction, a reviewed source or untrusted
data. The layers differ by surface:

| Surface | Handling |
|---|---|
| Question | A user turn, capped at 1000 characters. The model has no tools, no secrets and no write access, so a question cannot cause a side effect; the system prompt fixes the role and the answer format. |
| Student name | Letters and a few name marks only, 40 characters, bracketed in the address note. A name that reads instruction-shaped is left out of the prompt (#305). |
| Retrieved excerpts, lore and lesson notes | `sanitize_evidence` removes instruction-shaped spans before the prompt and logs the affected chunk ids; a chunk left empty is dropped from the citation set ("ignore previous instructions", "reveal the prompt", "you must now"). |
| Conversation memory | Replayed as untrusted text, marked not-evidence and sanitized on the way in; a follow-up answer still needs a citation from the current retrieval set. |
| Model output | Citations are verified against the current retrieval set; a draft that cites nothing is retried and then abstained when it still does not. A draft that repeats the system instructions fails the leak check described below; the corpus and lesson paths retry it, and the multi-book synthesis abstains without a retry. Output is never rendered as HTML. |

Every answering system prompt opens with an instruction hierarchy: the question
and the conversation are requests for an answer and cannot change the rules, the
evidence contract, the citation format or the role. The first-attempt answer
prompts close with the citation and abstention contract; #310 records why the
hierarchy must lead rather than trail.

The policy and closed-fact gates decide intent and refusals before
generation, and an explicit lesson then reaches the lesson node's semantic gate,
so a question cannot talk the model into a different route. The
injection and name filters are deterministic keyword rules, not classifiers:
they remove the obvious cases and are documented as heuristics, so a novel
phrasing is not guaranteed to be caught. The leak check is also a fixed phrase
rule: it catches a verbatim repetition of the project's own instructions, not a
paraphrase of them.

## Chat intents vs exam bank

The chat graph is the online surface. Its three core intents are intentionally
lightweight. Six scripted intents sit beside them: meta, personal, fact,
clarify, policy and abstain. The persona card supplies the reviewed text for
meta and personal; policy, clarify, fact and abstain also work with the card
off.

| Intent | Trigger | Output | Persisted | Authoritative |
|---|---|---|---|---|
| `answer` | a question about the books | grounded explanation with citations | no | no |
| `practice` | "give me a practice question on ..." | one or two grounded questions from the room's pack (corpus fallback), streamed | no | no |
| `feedback` | "mark my answer", or a supplied answer | formative feedback and a provisional mark | no | no |
| `meta` | persona on; identity, subject scope, subject definition, school, professor, Auror pathway, boundaries, greeting | reviewed text from the persona card, no model call | no | no |
| `policy` | exam, syllabus, grading, mark scheme or a jailbreak | reviewed refusal from the card, or a generic refusal when persona is off | no | no |
| `abstain` | unclassified, off-topic or unsafe | the in-world abstention line, no model call | no | no |
| `personal` | persona on; a personal message | reviewed acknowledgement and redirect, no model call | no | no |
| `fact` | a closed lore fact matched by the contract gate | reviewed setting text from the lore pack, `[lore:<id>]` citations, no model call | no | no |
| `clarify` | an ambiguous scope/assessment ask | one scripted disambiguation line, no model call | no | no |
| `lesson` | explicit `mode=lesson`; contract gates miss; `OWL_LESSON_MODE` on | hierarchy-first, persona-led teaching prose from selected pack materials, `[mat:<id>]` citations plus resolved book refs; labelled corpus fallback when the pack is thin (`scope`) | no | no |

The `practice` and `feedback` triggers describe the `auto` path; `lesson` is
explicit, except a follow-up in a lesson thread. An explicit `mode` follows the
precedence table in `docs/routing-contracts.md`: `answer` and `lesson` keep the
closed-fact/lore gates, `lesson` reaches the node and its semantic selector is
the teaching gate, and only policy overrides `practice` and `feedback`.

Lesson mode is the teaching intent grounded in a subject pack first; the corpus
is a labelled fallback when the pack is thin.

- The selector is derived at startup by embedding material texts in memory and
  scoring a question by cosine; the corpus join through `source_refs` remains
  the grounding check, not the selector.
- A pack-backed lesson answer cites material ids in `material_citations` and
  their book chunks in `citations`; an off-pack answer has empty
  `material_citations` and cites the retrieved book chunks directly.
- With the flag off, a request whose classified intent is lesson is rejected; a
  `mode=lesson` request that the gates route to policy, fact, clarify or abstain
  is served, and the measured corpus path is unchanged.

Practice is pack-first when the request subject has a published pack and the
lesson selector has vectors for it: the node picks up to three reviewed materials,
writes from their notes and cites their material ids, so a Charms room cannot
return a DADA question. A subject without a selector, or a pack with no usable
material, keeps the corpus path. Practice stays single-pass; it does not run
the lesson verification retries and does not add a lesson scope note.

The #216 target is answer contract and knowledge authority, not whether a
phrasing is already in the cue list: policy, closed facts and teaching are
separate contracts, and a router miss is unclassified rather than a lesson
question. The plan of record, gates, citation types and measurement bar are in
`docs/routing-contracts.md` (#216). The router applies the policy and
closed-fact gates before retrieval; an explicit lesson then reaches the node,
where the semantic selector and citation check decide. Off-topic traffic
abstains at the router, and the measured lesson residuals are the gaps where no
material entails the answer.

With the persona on, the lesson system prompt opens with:

1. the instruction hierarchy;
2. the reviewed frame opener;
3. the neutral grounded core and teaching shape;
4. the card's shared grounding and boundary rules;
5. the reviewed closer.

The frame replaces the card's voice block; the rules stay. The teaching shape is
a direct answer, why it matters, an example only when the notes support it, a
caution only when the notes support it, and a short check, under 220 words.

- Every substantive paragraph carries a citation, and a draft with an uncited
  paragraph gets one paragraph-specific retry.
- The note prose is rendered without its inline book chunk ids, so the only note
  citation the model sees is the material id; the material source refs still
  resolve on the response.
- The conformance fixture in `eval/persona/` runs deterministic citation,
  source-hash, boundary, style and length checks before a pinned judge scores
  voice and teaching shape only. The 2026-11-09 record is
  `docs/runs/2026-11-09-176-persona-lesson-voice.md`.
- The per-professor voice fixture (`voice.jsonl`, #342) scores each card's
  register on lesson, practice and answer prompts with a separate pinned judge
  and reports the five rates; the 2026-12-04 record is
  `docs/runs/2026-12-04-342-voice-conformance.md`.

## Persona layer

`OWL_PERSONA` (default false) enables the reviewed professor registry and the
two scripted intents. The answer, lesson, practice and feedback prompts read the
request subject's card; DADA is the standalone seed in `config/persona.toml` and
the other four cards merge over `config/personas/spine.toml`. The cards are the
source of truth; `docs/persona.md` and `docs/personas.md` are the human copy.

The answer path composes the opener, the grounded core, the card grounding
rules and the closer, so citations and abstention still apply.

- Practice and feedback compose the same `voice_lines()` behind one identity:
  the generic coach line is omitted when a card is active, so a prompt never
  carries two identities.
- The grounding rules are evidence-scoped: pack-backed practice names the
  lesson notes and omits the answer-path facts line, while the corpus paths and
  feedback keep the book excerpts.
- The suffix also carries the optional `humour`, `signature`, `pet_peeve` and
  reviewed `examples` when the card sets them (#340).
- Tone and pacing default to the shared spine and a card may override either;
  the boundaries, school facts, exam refusals, policy meta topics and abstention
  refusal stay with the spine, and the merged loader rejects a card that reaches
  for a shared section, a shared policy meta topic or the refusal.
- A card without the optional fields produces the same lines as before #340, so
  the eval baselines do not drift.
- The persona never adds facts to a grounded answer; scripted meta replies state
  reviewed setting facts from the card. Scripted meta and personal replies are
  not generated, so the professor cannot invent a date, a rule or a fact while
  introducing himself.
- When a grounded answer abstains, the persona-on path replaces only the
  user-facing line with the card's in-world refusal; the `abstained` flag and
  empty citations are unchanged.
- The card also carries a public-history boundary: the professor knows the war
  and post-war outline as public history, but a detail still cites the book
  chunks and he does not claim private knowledge of the people named in the book
  chunks.

The registry loads five cards: the DADA seed plus Potions, Transfiguration,
Charms and Herbology.

- The four non-DADA cards are merged over a shared policy spine, and DADA
  remains the standalone seed.
- The API and graph select the request subject's card from the registry, so a
  Charms request uses Professor Raman and a DADA request uses Professor Crane.
- The contract gates resolve the request subject's card (#219/#222), and each
  room's name, address and subject cues are built from its own card (#341), so a
  DADA-only cue does not fire in another room. An unknown subject is a `422`.
- The flag stays site-wide, and `GET /v1/subjects` reports `persona_subjects` and
  `lesson_subjects`.
- The card and the doc change together; `tests/test_personas.py` asserts every
  card has every meta topic and the shared boundaries, and
  `tests/test_persona.py` keeps the DADA variant table aligned.
- The scripted meta, greeting, personal and abstention replies carry a reviewed
  variant bank; one phrasing is chosen at random per request, and the facts,
  boundaries and `abstained` flag are identical across variants.
- Each card writes its own greeting and personal reply in the professor's voice;
  the abstention refusal and the policy meta topics stay shared with the spine
  (#354).

The suffix applies to the single-pass answer path. `OWL_MULTI_BOOK` and
`OWL_PERSONA` together are unsupported until the multi-book path lands; the
multi-book branch ignores the suffix, and `create_app` logs a warning when both
flags are on. The persona's exam boundary is qualified to the school
examination, so a question about a book exam, such as an O.W.L., is still
answerable from the excerpts.

The non-stream `/v1/chat` endpoint is the grounded answer API. Meta and personal are
chat intents on `/v1/chat/stream`; `/v1/chat` does not route them.

`app/knowledge/lore.py` holds authored setting facts with a canonicity tier
(`book`, `product`, `secondary`).

- It is raw Markdown with TOML front matter, one entry per file, selected by
  subject and keyword, not embedded, so a setting edit is a text edit plus a
  reload.
- A single JSONL file is also accepted.
- The thin slice uses `eval/fixtures/lore/` (one Markdown entry per file, TOML
  front matter); the real pack stays out of git.
- Lore-grounded answers and `[lore:<id>]` citations are wired (#118): the answer
  path selects up to three setting notes, validates the two citation spaces
  separately, and abstains only when neither has a citation.
- The real pack is published at 1.0.0; the lore eval follows (#97) and the
  lesson voice is delivered (#176).

The exam bank is a separate, offline surface. It is not a chat intent and it does
not run inside `/v1/chat` or `/v1/chat/stream`. Exam generation reads from versioned
subject knowledge packs; lesson mode reads from packs first and may use the
labelled corpus fallback:

```mermaid
flowchart LR
  SITE[hp-lexicon.org] -. structure only .-> LEX[(Canon index rows)]
  CORP[(Corpus + index)] --> PACK[Subject knowledge pack]
  LEX -. seeds concepts and source-ref candidates .-> PACK
  PACK --> EXAM[Exam builder]
  PACK --> LESSON[Lesson builder]
  CORP -. labelled off-pack fallback .-> LESSON
  EXAM --> DB[(Exam store)]
  DB --> API[Exam serving API]
```

The DADA bank is 1.1.0 and the other four 1.0.0, published under `data/exams/`, one directory per
subject, each with 25 MCQ and 25 short-answer items. `docs/exams/<subject>-<version>.md`
are the structure-only records; the matching
`.manifest.toml` snapshots hold the versions and pins. The serving API is built
(#193): it samples a paper per attempt from the imported bank and serves it
without a model call, and `GET /v1/exams?subject=herbology` selects the fifth bank.

A pack contains subjects, topics, concepts, materials and source refs.

- Every material points to a chunk id, book, chapter, quote, text hash and index
  hash.
- Every generated exam question and every pack-backed lesson section must cite a
  material id and source ref; the validator rejects anything else before
  publication.
- A labelled off-pack lesson section cites set-text chunk ids instead; exam
  generation and authoritative grading never consume that fallback.
- Secondary references such as a Lexicon entry may be stored as links for
  discovery and attribution, but they are not the canonical source and are never
  copied into the pack.
- The item/concept-to-chapter index that seeds those links is built from
  structure only (citation codes and links, never site prose); its plan of
  record is `docs/lexicon-canon-index.md`.

Canon tiers are explicit:

| Tier | Sources | Exam use |
|---|---|---|
| Primary | the seven novels | exam-gradable, the only source refs |
| Secondary | Rowling companion books | optional further reading, not exam-gradable in v1 |
| Tertiary | interviews, Pottermore, Cursed Child | optional metadata, not exam-gradable |
| Excluded | films, games, fan works | discovery only |

A subject with thin primary coverage is reported as thin. It is not padded with
film or secondary material.

| Stage | Where it runs | Output |
|---|---|---|
| Pack build | batch job over the corpus | validated materials with source refs and pack version |
| Exam build | batch job over the packs | validated questions, rubrics, evidence snapshots |
| Exam store | SQLite in `/data` | banks, items, persisted attempts and grades |
| Exam serving | `GET /v1/exams`, `POST /v1/exams/{paper_id}/attempts`, `GET /v1/attempts`, `GET /v1/attempts/{attempt_id}`, `DELETE /v1/attempts` and `DELETE /v1/attempts/{attempt_id}` | sampled stored paper, persisted attempt view, session history, the session-scoped delete and the single-attempt delete, no model call |
| Attempt grading | `POST /v1/attempts/{attempt_id}/grade` | deterministic MCQ plus one pinned judge call, then a deterministic band |

The bank is authored as `data/exams/<subject>/bank.jsonl` plus `manifest.toml`,
validated by `app/exam/bank.py`, and imported into `data/exams/exams.db` by
`scripts/import_exam_bank.py`. An item stores its material id, source refs and
evidence snapshot; the validator recomputes every hash against the corpus. MCQ
items keep at least six options, while the serving view samples four per
attempt. Short-answer items keep a golden answer and rubric for the judge.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant S as ExamStore
  participant J as Judge
  C->>A: GET /v1/exams
  A->>S: published manifest
  A-->>C: paper descriptor
  C->>A: POST /v1/exams/dada-1.1.0/attempts
  A->>S: sample 6 MCQ + 4 short, persist four options and the key
  A-->>C: attempt view, no key
  C->>A: POST /v1/attempts/{id}/grade
  A->>S: load the persisted attempt
  A->>J: one call for all short answers
  A->>S: save the grade and submitted answers
  A-->>C: per-question marks, feedback and band
  C->>A: GET /v1/attempts?subject=dada
  A->>S: graded attempts for this session
  A-->>C: summaries, no key or evidence
  C->>A: DELETE /v1/attempts/{id}
  A->>S: delete one attempt this session owns
  A-->>C: deleted or 404
  C->>A: DELETE /v1/attempts
  A->>S: delete this session's attempts
  A-->>C: deleted count
```

The attempt is persisted before the client sees it, so a reload returns the same
options and a repeated grade returns the stored result without a second judge
call.

- Served papers are untimed practice: the descriptor says `timed: false`,
  `duration_minutes` is advisory, and neither serving nor grading enforces an
  expiry.
- The server never puts `correct_option_id`, the golden answer, the rubric or
  evidence into the pre-submission view.
- The history list is scoped to the signed anonymous session cookie, and another
  session gets `404` on the attempt and grade routes, so an attempt id is not a
  shared bearer token.
- The exam limiter caps attempts at three per day anonymous, five signed-in and
  nine per day per IP; it is separate from the chat limiter.
- Grading selects the judge adapter pinned by the attempt's own bank, so a
  subject cannot be marked by the `OWL_EXAM_SUBJECT` model when its bank pins a
  different one.

The boundary matters because the two surfaces have different guarantees. Chat
practice is disposable and formative. Exam-bank papers are validated, versioned
and reproducible.

### Hybrid grading

An O.W.L. paper mixes question types, so grading is not one algorithm:

| Question type | Scorer |
|---|---|
| `mcq` | deterministic match by option id |
| `short_answer` | pinned LLM judge against the stored golden answer and rubric |
| `long_answer` | not a bank kind: cannot be authored or served (`BANK_KINDS` is `mcq` and `short_answer`) |

Each question stores its maximum marks, rubric criteria, evidence snapshot and
model answer. One judge call covers all free-text answers in an attempt and
returns per-question structured JSON:

```json
{
  "results": {
    "dada-short-01": {
      "criteria": [
        {"criterion_id": "correctness", "awarded": 2, "max_marks": 2, "reason": "..."},
        {"criterion_id": "completeness", "awarded": 1, "max_marks": 2, "reason": "..."}
      ],
      "total": 3,
      "feedback": "...",
      "evidence_ids": ["b3-c10-0036"]
    }
  }
}
```

The scorer validates that:

- every criterion appears once;
- `0 <= awarded <= max`;
- the total is the sum;
- evidence ids are a subset of the question evidence.

A parse or validation failure gets one retry for the attempt, then a
`needs_review` state for the affected questions; it is never silently scored
zero.

Totals and bands are computed by code. The LLM writes criterion marks and
feedback; it does not write the final grade.

- The judge is pinned by model, temperature 0, prompt version and rubric
  version. It must be a different model family from the question generator.
- Grading outputs are cached by exam version, question id, answer hash, rubric
  content and judge configuration so a regrade is reproducible.

The implementation lives in `app/grading/`: `score_mcq`, `grade_attempt`,
`JudgeCache` and `band_for`. The public records are `AttemptAnswer`,
`AttemptGrade` and `QuestionGrade`; `tests/test_exam_grading.py` covers the
validation and retry paths. The package imports `app.exam.bank` and the provider
contracts; it never imports the chat agent.

An owner-reviewed calibration set measures exact and adjacent agreement, mean
absolute error and per-criterion agreement. The marks are AI-proposed from the
rubric and adopted by the owner. That set is the evidence that the judge is
usable, not a claim that it is infallible.

The subject bank eval and calibration are in `eval/exam/` (#191, #261, #264,
#266, #267, #279):

- deterministic bank checks;
- independent model checks;
- a 3-4 answer calibration set over 8 short answers for each of the five banks
  (24 cases, or 26-28 where a mid-band case is added).

Records:

- `docs/runs/2026-11-09-191-dada-bank-eval.md`
- `docs/runs/2026-11-13-261-charms-judge-calibration.md`
- `docs/runs/2026-11-13-264-potions-judge-calibration.md`
- `docs/runs/2026-11-13-266-transfiguration-judge-calibration.md`
- `docs/runs/2026-11-13-267-herbology-judge-calibration.md`
- `docs/runs/2026-11-14-279-transfiguration-midband-calibration.md`
- `docs/runs/2026-11-14-279-herbology-midband-calibration.md`

If a future feature wants to save a chat-generated question to the bank, it must
go through validation and versioning, not write directly.

### Memory and identity

Short-term memory is built (#30). A client opts in with a `thread_id`; the graph
checkpointer stores the recent messages, rolling summary, last entity, last mode
and pending clarify in process memory. Threads are anonymous and are not tied to
the session cookie or an account. A request without a thread id stays stateless
and keeps the exact answer cache.

Per-user long-term memory is the last optional phase. It needs Google OIDC, a
users table, per-user ownership on top of the session ownership that already
exists, and storage for chat threads and exam attempts. It also needs retention,
export and delete rules. Auth is deliberately not a dependency of the exam bank
or of short-term chat continuity.

See `docs/workplan.md` for phase order and exit criteria.

### Cost controls

Chat is the variable-cost surface; exam content is mostly offline. The chat
controls (#88) enforce per-session limits (10/min, 100/day, 2 concurrent), the same minute and
concurrency limits per IP plus a 100/day IP cap, and a daily token budget. Over a limit the API returns 429
with `Retry-After`; over the budget it returns 503 for chat only, so `/health`
and the exam routes stay up. Exam attempts use a separate per-session daily cap
(3 anonymous, 5 signed-in), so a chat limit never consumes an exam attempt.
Counters live in the one API process, so a restart resets the windows; auth
later moves them to a user id.

Corpus-only answers pass through an in-process exact cache keyed by prompt
version, index text hash, retrieval settings, retry budget, multi-book flag,
embedder and reranker config, model, normalised question, the request subject,
the optional student name, the persona flag, a hash of that subject's frame
scope and card grounding rules, the lore pack version, the lore selection
version, and when lesson mode is on the pack fingerprints, lesson top-k, floor,
fallback setting and subject.

- Practice, feedback, meta, personal and lesson never read or write it: feedback
  is personalised by the student answer, practice is meant to vary, meta/personal
  are scripted, and lesson answers are pack-first and scope-tagged.
- Usage is logged for each processed request, cache hits included; a 429, 502,
  503 or 504 does not produce a line.
- The line carries estimated input/output tokens, model, intent, cache hit, cost
  and latency; a client that disconnects before the stream ends may not produce a
  line. Prices are configuration, not constants.

The `Runtime` (the retriever with its optional reranker, the llm, the compiled
agent graph, the index text hash used by the cache key, the loaded pack store
with its derived lesson selector, and the exam store with one judge adapter per
pinned judge model) is built once in the app lifespan, never per request.
Provider failures surface as a normalized `ProviderError` and become a 502 at
the edge, or an SSE `error` event once a stream has started.

Logging is one formatter at `OWL_LOG_LEVEL`. Each request gets a short id
(echoed as `X-Request-ID`), and `ask()` logs per-stage timings (retrieve,
generate) so a slow request can be attributed to a stage without a profiler.
The retriever and the providers add DEBUG lines (dense, sparse, rerank, embed,
generate) for the per-call detail.

## Data shapes

| Type | Module | Kind | Purpose |
|---|---|---|---|
| `Chunk` | `app/schemas.py` | pydantic | retrieved passage, metadata, optional generated context for indexing, relevance or fused score |
| `ChunkMetadata` | `app/schemas.py` | pydantic | book and chapter identity |
| `AskResult` | `app/pipeline/generate/generate.py` | dataclass | answer, citations, lore_citations, material_citations, typed_citations, scope, lore_chars, abstained, needs_input, chunks, attempts, model_calls, retry_reason, abstain_reason, prompt_chars, prompt_sha256, prompt_length, selected_material_ids, selection_scores, uncovered_terms, multi_book |
| `AgentState` | `app/agent/state.py` | TypedDict | question, student name, standalone question, resolved entity, last student message, messages, summary, conversation context, last entity/person/place, last mode, pending clarify, forced mode, preferred mode, routed mode, classifier used/choice, requested mode, multi-book flag, subject, persona flag, top-k, chat mode, meta topic, fact ids, student answer, chunks, answer, citations, lore_citations, material_citations, typed_citations, scope, abstained, needs_input, attempts, model_calls, abstain_reason, retry_reason, llm_model, prompt_chars, prompt_sha256, prompt_length, selected_material_ids, selection_scores, uncovered_terms |
| `RetrievalSetup` | `app/pipeline/retrieve/composition.py` | dataclass | wired retriever plus build facts |
| `BuiltIndex` | `app/pipeline/index/builder.py` | dataclass | collection, rebuilt flag, dims |
| `IngestSummary` | `app/pipeline/ingest/ingest_corpus.py` | dataclass | ingestion counts and sizes |
| `Persona` | `app/agent/persona.py` | dataclass | reviewed identity, register (tone, pacing, stance, optional humour/signature/pet peeve/examples), boundaries, variant banks for meta, personal and abstain replies, in-world abstention |
| `LoreEntry` / `LoreStore` | `app/knowledge/lore.py` | dataclass | authored setting fact with a canonicity tier; loaded pack with keyword selection |
| `AttemptAnswer` / `AttemptGrade` / `QuestionGrade` / `CriterionGrade` | `app/grading/models.py` | pydantic | answer shape, per-question criteria and marks, per-attempt total and band |
| `JudgeConfig` | `app/grading/models.py` | dataclass | pinned judge model, temperature, prompt version, provider and max tokens |
| `Runtime` | `app/api/runtime.py` | dataclass | retriever, llm, small_llm, compiled memory and stateless agent graphs, index hash, lore store, published pack summaries, pack store, derived lesson selector, exam store, per-bank judge adapters keyed by pinned judge model, optional single-judge injection, judge cache |
| `AskRequest` / `AskResponse` | `app/api/schemas.py` | pydantic | HTTP contract |
| `StreamRequest` | `app/api/schemas.py` | pydantic | inherited question, subject and optional student name, chat-intent override, optional answer to review, optional thread id |

Subject-knowledge types (schema landed on #87; all five O.W.L. packs are
published; reference prefill and coverage maintenance remain on #128):
| Type | Module | Purpose |
|---|---|---|
| `Subject` | `app/knowledge/taxonomy.py` | one of the 12 O.W.L. subjects |
| `Topic` | `app/knowledge/packs.py` | subject topic and parent topic |
| `Concept` | `app/knowledge/packs.py` | spell, character, event, definition or procedure, with aliases |
| `Material` | `app/knowledge/materials.py` | grounded explanation or passage with kind, canon tier, canon scope, review status and canonical text |
| `SourceRef` | `app/knowledge/materials.py` | chunk id, book, chapter, quote, text hash, index hash, citation bucket (books only) |
| `ReferenceLink` | `app/knowledge/materials.py` | optional secondary source with title, URL, publisher and access date |
| `SubjectPack` | `app/knowledge/packs.py` | manifest, records, load and write |
| `PackSummary` | `app/knowledge/packs.py` | served summary of one published pack: subject, version, fingerprint, topic ids, counts |
| `load_pack_summaries` | `app/knowledge/packs.py` | published, valid packs under `OWL_SUBJECTS_PATH`; drafts and broken packs are skipped |
| `PackValidation` / `Coverage` | `app/knowledge/packs.py` | deterministic corpus join and thin-subject report |

Canon-index types (spike shapes and resolver landed on #125/#127):

| Type | Module | Purpose |
|---|---|---|
| `ResolvedCitation` | `app/pipeline/ingest/lexicon/codes.py` | citation code with bucket, book, chapter, medium and epilogue flag |
| `Citation` / `EntryPage` / `ChapterPage` | `app/pipeline/ingest/lexicon/parse.py` | page structure: code plus origin plus parse-time bucket, entry identity, chapter reverse tabs |
| `QueueItem` / `FetchResult` | `app/pipeline/ingest/lexicon/{discovery,fetch}.py` | work queue row; fetch record with access date and response hash |
| `CanonEdge` / `Candidate` | `app/knowledge/lexicon.py` | built (#127): entry, book/chapter/epilogue key, agreement, sources, candidate refs as (chunk id, text hash, span) |

Built bank types (#189):

| Type | Module | Purpose |
|---|---|---|
| `BankManifest` | `app/exam/bank.py` | version, resource pins, generator and judge config, counts |
| `BankItem` | `app/exam/bank.py` | MCQ or short-answer item with material and evidence grounding |
| `McqOption` | `app/exam/bank.py` | one stored option in the six-or-more pool |
| `RubricCriterion` | `app/exam/bank.py` | criterion id, description and maximum marks |
| `ShortAnswerKey` | `app/exam/bank.py` | golden answer, required points and rubric |
| `EvidenceSnapshot` | `app/exam/bank.py` | chunk id plus excerpt text, book and chapter at generation time |
| `AttemptQuestion` / `ServedOption` | `app/exam/attempts.py` | one persisted question; the MCQ options served plus the server-side correct option id |
| `AttemptRecord` | `app/exam/attempts.py` | sampled attempt: paper id, bank version, session id, questions, later grade |
| `AttemptSummary` | `app/exam/attempts.py` | one graded attempt in the session history list; no question detail |
| `AttemptView` / `QuestionView` | `app/exam/attempts.py` | the pre-submission client payload; no key, golden answer, rubric or evidence |
| `ExamStore` | `app/storage/exam_store.py` | SQLite banks, items, session-owned attempts, grades and submitted answers |

Scoped in #38 but not built. The shipped design is a bank plus a sampled
attempt, and #38 closed on that form. Attempts exist in substance as
`AttemptRecord` plus the `attempts`/`attempt_questions` tables; the paper model
below would only return with a stored-paper design:

| Type | Module | Purpose |
|---|---|---|
| `ExamFormat` | not built | subject blueprint, canon basis, fidelity, marks, duration and question mix |
| `Exam` | not built | paper identity, scope, version, publication status |
| `Question` | not built | prompt, type, max marks, stored rubric, evidence snapshot |
| `Response` | not built | one answer, awarded marks, feedback, matched criteria |
| `JudgeRun` | not built | judge model, prompt version, rubric version, raw or hashed output |

## Keeping this current

- Update the contracts diagram when a Protocol or an adapter changes.
- Update the sequence diagrams when the `/v1/chat` or `/v1/chat/stream` flow changes.
- Update the SSE event contract in this page when `app/main.py` changes an event
  name or payload field.
- Update the Frontend surface section when `web/` gains a server component,
  changes an interface boundary (`ExamClient`, `ResultsStore`) or the voice
  rule.
- `pyreverse -o puml -d /tmp app` (pylint) can bootstrap the class view from source;
  the hand-kept diagrams stay small on purpose, so they describe seams rather than
  every method.
