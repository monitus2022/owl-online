# Run record: #339 lexical teaching veto removal

- Date: 2026-12-03
- Run ids (experiment record): RAG `20261203T151142Z` (discarded), `20261203T151234Z` (discarded), `20261203T151531Z` (gated)
- Ticket: #339 (remove the lexical teaching veto)
- Config: `rag-eval`
- Baseline: RAG `20261113T082614Z` (`eval/results/rag-baseline.json`)
- Artifacts: `eval/results/rag-20261203T151142Z.json`, `eval/results/rag-20261203T151234Z.json`, `eval/results/rag-20261203T151531Z.json` (local, gitignored)

## Configuration

| Field | Value |
|---|---|
| Generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.0 |
| Judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| Embedder | local `qwen3-embedding:0.6b` |
| Reranker | Bedrock `amazon.rerank-v1:0`, pool 50, floor 0.0 |
| Chunking | size 500, overlap 75, min size 200 |
| Retrieval | top-k 5, rrf_k 60, candidates 50, sub-query quota 0 |
| Retry budget | 1 |
| Lesson fixture | `eval/rag/fixtures/lesson.jsonl`, SHA-256 `de4e373b1acf`, judged sample 30 |
| Multi-turn fixture | `eval/rag/fixtures/multiturn.jsonl`, SHA-256 `1a86ba5c554d` |
| Lesson settings | top-k 3, cosine floor 0.58, fallback on, persona on |
| Packs | Charms 1.0.0 `12e1ee2fe077a004`, DADA 1.0.0 `e7139cbcc23eaa5c`, Herbology 1.0.0 `da6804d846814ec9`, Potions 1.0.0 `bc75045e02412ffe`, Transfiguration 1.0.0 `81c6cd2c91cb975f` |
| Index text hash | `aca4c57462d449f5` |

## Why

#339 removes the lexical `content_terms(question) & teaching_terms` veto from
the router. The RAG eval does not route through the router for the lesson
fixture; it calls `ask_lesson` directly. This run is the required no-regression
check, and the first two attempts exposed a poisoned judge cache rather than a
code change.

The first two runs reported `judged=29` and failed the `lesson_judged` count
gate with a zero band. The missing item was `lesson-herbology-04`: its cached
faithfulness reply in `eval/.cache/rag/` was an empty string, so
`parse_faithful` returned `None` and the item was excluded. The cache file was
removed and the third run judged 30 of 30. The first two run ids are kept in
this record rather than rewritten.

## RAG metrics

| Metric | Baseline | Shipped | Delta | Gate |
|---|---:|---:|---:|---|
| Lesson selection precision@3 | 0.6405 | 0.6405 | 0.00 | pass |
| Lesson selection recall@3 | 0.9660 | 0.9660 | 0.00 | pass |
| Lesson scope accuracy | 0.9839 | 0.9839 | 0.00 | pass |
| Lesson citation recall | 0.9615 | 0.9327 | -0.0288 | within 0.05 band |
| Lesson false refusal | 0.0000 | 0.0000 | 0.00 | pass |
| Lesson abstention accuracy | 1.0000 | 1.0000 | 0.00 | pass |
| Lesson citation validity | 1.0000 | 1.0000 | 0.00 | pass |
| Lesson source hash | 1.0000 | 1.0000 | 0.00 | pass |
| Lesson faithfulness | 4/30 (0.1333) | 8/30 (0.2667) | +0.1333 | pass |
| Lesson length violations | 11 | 18 | +7 | reported, not gated |
| Multi-turn query accuracy | 1.0000 | 1.0000 | 0.00 | pass |
| Multi-turn mode accuracy | 0.8889 | 0.8889 | 0.00 | pass |
| Multi-turn citation accuracy | 0.5758 | 0.5758 | 0.00 | pass |
| Multi-turn false refusal | 0.0909 | 0.0909 | 0.00 | pass |
| Multi-turn comparison accuracy | 0.1667 | 0.1667 | 0.00 | pass |
| Context contamination | 0 | 0 | 0 | pass |

The `lesson_judged` count is 30 in the gated run and 29 in the two discarded
runs. The citation-recall move is inside the gate band and is not caused by the
router change: the lesson path, selector, prompt and retriever are untouched.
The #310 run recorded 0.9615 citation recall and 11/30 faithfulness; this run is
lower on those judge-dependent numbers, and the difference is recorded rather
than hidden. The deterministic lesson checks (selection, scope, false refusal,
citation validity, source hash) are unchanged.

## Routing gates

The deterministic gates do not use the RAG stack:

| Gate | Result |
|---|---|
| `scripts/measure_routing.py` | PASS: 0 policy leaks, 0 authority bleed, 0 false abstain, 0 fact mismatch, 0 over-clarify, 0 abstain misroute, 0 lesson misroute, 0 lesson false refusal; 4 teaching residuals (`abs-006`, `abs-019`, `abs-023`, `abs-024`) |
| `scripts/measure_subject_routing.py` | PASS: same zero counts plus 0 fixture fact-id errors; 5 cross-subject teaching residuals (`chr-009`, `dad-009`, `her-009`, `pot-009`, `tra-009`) |
| `scripts/measure_paraphrase_routing.py --check` | PASS |
| `scripts/run_eval.py --check` | PASS |
| `scripts/run_rag_eval.py --check` | PASS against `rag-baseline.json` |

The 207-item and 55-item fixture JSONL files are byte-identical. Their hash
tests pass. The router contract and the lesson-node outcome are reported
separately; `eval/routing/selector_stub.py` runs the real node with the corpus
fallback off and a deterministic citing model.

## Reading

- The router no longer abstains on a lexical miss for an explicit lesson. Four
  DADA abstain items and five cross-subject items now reach the lesson node;
  with the corpus fallback off, the node gate returns no material for all nine,
  so they abstain and are teaching residuals, not abstain misroutes. With the
  shipped default fallback on, a selector miss can serve a labelled off-pack
  corpus answer instead; the gate in this record is the fallback-off contract.
- Every recorded lesson item that the stub covers still reaches the node and
  answers. The router contract matrix is unchanged for policy, persona, lore,
  clarify and the 40 gold lesson items.
- The RAG gate passes. The judge-dependent metrics are noisy across runs and
  two runs were discarded because a cached empty judge reply removed one item
  from the denominator.
- #250 remains open as the lesson false-refusal and coverage follow-up. The
  lexical-veto half is delivered here and should not be run twice.

## Reproduce

```
uv run python scripts/measure_routing.py
uv run python scripts/measure_subject_routing.py
uv run python scripts/measure_paraphrase_routing.py --check
uv run python scripts/run_rag_eval.py
uv run python scripts/run_rag_eval.py --check
uv run python scripts/run_eval.py --check
```

## Printed summary

```text
run_id: 20261203T151531Z
config: rag-eval
generator: openrouter/qwen/qwen3-30b-a3b-instruct-2507
judge: deepseek/deepseek-v4.1-flash-1017
lesson fixture: de4e373b1acf (judged sample 30)
multi-turn fixture: 1a86ba5c554d

lesson
  total=62 answerable=52 unanswerable=10
  selection precision@3=0.6405 recall@3=0.9660
  scope accuracy=0.9839 citation recall=0.9327
  false refusal=0.0000 abstention accuracy=1.0000
  citation validity=1.0000 source hash=1.0000
  mixed n=1 scope=1.0000 citation=1.0000 false refusal=0.0000
  off-pack n=1 scope=1.0000 citation=1.0000 false refusal=0.0000
  mean words=205 max=291 at-or-over-limit=18
  judged=30 faithfulness=0.2667

multi-turn
  conversations=17 turns=36
  query accuracy=1.0000 mode accuracy=0.8889
  citation accuracy=0.5758 false refusal=0.0909
  abstention accuracy=1.0000
  referral target accuracy=0.0000 comparison accuracy=0.1667
  context contamination=0

errors: 0
```
