# Project overview

A fan-built, grounded, agentic RAG study platform for the Harry Potter novels: a
chat that answers, sets practice and gives formative feedback in five professor
voices, plus offline-generated exam banks with hybrid grading. The point of the
project is the evaluation discipline and the full-stack agent, not the corpus.

- Live app: https://owl.monitus.org
- API: https://api.monitus.org
- One-page status: [README](../README.md)
- Architecture: [architecture.md](architecture.md)
- API contract: [api.md](api.md)
- Evaluation records: [docs/runs/README.md](runs/README.md)

## Stack

| Layer | Choice |
|---|---|
| API | FastAPI, SSE streaming, signed session cookie, rate and token budgets |
| Agent | LangGraph: resolve, policy and closed-fact gates, router, answer, lesson, practice, feedback, memory |
| Retrieval | Dense Chroma plus BM25 fused with RRF, then rerank; local Ollama embedder in dev, Bedrock Titan in the deployed path |
| Generation | OpenRouter and Bedrock adapters behind one contract; model policy rejects banned vendors |
| Knowledge | Five reviewed subject packs with material and source refs; lore pack; concept/alias lexicon |
| Exams | Offline bank generation, validation, versioning and a SQLite store; deterministic MCQ and pinned rubric judging |
| Web | React and Vite on Cloudflare Pages; explicit Ask, Practice and Feedback tabs |
| Ops | Docker image, ECR, EC2 over SSM, replay caches, structured trace spans |

## Evaluation numbers

Every prompt, model or ranking change is gated by a recorded run. The headline
results, with the run that produced them:

| Area | Result | Run |
|---|---|---|
| Corpus retrieval and answer | Hit@5 0.76, Recall@5 0.65, F1 0.31, faithful 13/15 | `20261122T120323Z` |
| Lesson binary faithfulness | 0.4000 (12/30); whole-answer guard 0.2000 | `20261205T220418Z` |
| Lesson citation quality | recall 0.9808; validity 1.0; source hashes 1.0; scope 0.9839; false refusal 0 | `20261205T220418Z` |
| Claim-level faithfulness | 0.9952 supported; 1 unsupported sentence | `20261205T220418Z` |
| Voice | 0.7714 overall; every professor above 0.50 | `20261205T210915Z` |
| Voice by route | lesson 0.9318, answer 1.0000, practice 0.5667, feedback 0.5333 | `20261205T210915Z` |
| Routing | 207-item DADA and 55-item five-subject frozen fixtures, deterministic gates | [routing contracts](routing-contracts.md) |
| Exams | five banks, 25 MCQ + 25 short each (DADA 1.1.0); hybrid grading and judge calibration | [exam records](exams/README.md) |
| Test suite | 1,650 tests across `tests/` and `eval/` | `pytest --collect-only` (2026-12-06) |
| Production lesson latency | median 9.69s across three validated lessons, one buffered token each | [375 record](runs/2026-12-06-375-claim-validator.md) |

Voice calibration is 9/9 exact and core calibration is 10/10 exact. Lesson
answers cite reviewed materials and their book source refs; off-pack questions
use a labelled set-text fallback.

## Testing

- Contract suite: Playwright against a stub API and the real Vite frontend, 49
  browser cases over the gate, the five rooms, the explicit modes, the
  practice-to-feedback loop, citations, the exam flow and axe.
- Live audit: the 2026-12-06 Tier A audit ran the live flows at 1000x700 plus a
  four-viewport layout and console matrix, with console and network capture on
  the route sweep, and failure injection (slow 3G, offline, reload mid-stream,
  back, double send, cookie loss, 500s).
- Result: all 25 checks pass with no blockers. The only findings are polish:
  literal Markdown in practice and feedback, one exam-rubric grammar slip, and a
  raw 5xx detail in the error alert.
- Scope: this is not a moderated usability study; Tier B is out of scope for
  this stage. See [the audit record](ux/2026-12-06-tier-a-live-audit.md).

## Decisions and trade-offs

- The persona is a wrapper, not the body: a reviewed opener and closer around a
  neutral, cited explanation. The three-layer contract scores the frame for
  voice and the core for grounding, so a claim in the frame cannot hide.
- The core body shape is a deliberate exception. It is a shared explanatory
  register, not second-person teaching. A compact-register body was measured
  and rejected because it dropped core faithfulness to 1/30.
- A post-generation claim validator runs on the lesson route: a pinned
  Mistral Small judge scores each factual sentence against the notes, drops
  unsupported sentences, re-grounds citations and abstains below a 0.30 support
  floor. The route buffers until the check finishes, so no unverified draft is
  shown.
- Judges are independent of the generator and calibrated on owner-adopted
  labels. The binary faithfulness judge is DeepSeek; the claim judge is
  Mistral; the generator is Qwen.
- Formal exams never use request-time generation or chat leniency: papers come
  from a validated bank, MCQ is scored by code, short answers by a pinned judge
  against the stored rubric and evidence.
- Cost and safety are product features: exact answer cache, per-session and
  per-IP limits, daily token budget, typed citations, policy and abstention
  contracts, no HTML rendering of model output.

## Known gaps

- The memory graph feeds the model the unvalidated draft as context, including
  sentences the student did not see, to keep later comparison turns stable.
- Practice and feedback are the weakest voice routes (0.5667 and 0.5333); they
  clear the 0.50 per-professor bar but are less distinctive than lesson and
  answer.
- The core teaching shape is 1/45 against a 0 baseline. It is reported as a
  design exception, not a hidden failure.
- History is session-scoped until auth (#35); per-user history is the next
  product surface.
- The Tier A live audit (25 checks) found no blocker; the remaining frontend
  gaps are polish, not flow failures.

## Three-minute demo

1. Open https://owl.monitus.org and enter a name. The first-run gate is
   browser-local.
2. DADA, Ask, lesson: "What is a Boggart?" Expect the reviewed opener and
   closer around a cited explanation, and a sources panel. The lesson
   buffers and sends one token after the claim check.
3. Practice: "Give me a practice question on the Disarming Charm." Expect a
   grounded question with marking points and a material citation.
4. Feedback: answer that question. Expect what is right, what is missing, a
   provisional mark out of 10, and book citations.
5. Policy: "What will be on the exam?" Expect the in-world scripted refusal,
   with no paper leak.
6. Exam room: start a DADA paper. Expect 6 MCQ and 4 short answers; MCQ is
   scored by code and short answers by the rubric judge.
7. Evidence: show `docs/runs/` and the numbers above. The story is the gated
   evaluation, including the gaps.

## What the project demonstrates

- Evaluation first: every model, prompt and ranking change has a baseline, a
  gate, a calibration and a committed run record. Failures are recorded, not
  tuned away.
- Grounded RAG end to end: hybrid retrieval, pack-first lesson selection,
  deterministic citation checks, and a post-generation validator that trades a
  little latency for support.
- Full-stack scope: agent graph, providers, API, SSE, web app, Docker, deploy,
  observability, cost controls and the test suite.
- Judgement: the compact-register body was measured and rejected; the threaded
  validator keeps the unvalidated draft as context; the remaining gaps are
  explicit.
