# Run record: #340 persona voice schema

- Date: 2026-12-04
- Run ids (experiment record): corpus `20261203T221041Z`, RAG `20261203T222611Z`
- Ticket: #340 (persona voice schema and per-card tone/pacing)
- Config: `pinned` (corpus), `rag-eval` (lesson and multi-turn)
- Baseline: corpus `eval/results/baseline.csv`; RAG `20261113T082614Z` (`eval/results/rag-baseline.json`)
- Artifacts: `eval/results/20261203T221041Z.csv`, `eval/results/rag-20261203T222611Z.json` (local, gitignored)

## Configuration

| Field | Value |
|---|---|
| Generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.0 |
| Judge | `openrouter/deepseek/deepseek-v4.1-flash-1017` (the RAG summary prints the slug without the provider), temperature 0.0 |
| Embedder | local `qwen3-embedding:0.6b` |
| Reranker | Bedrock `amazon.rerank-v1:0`, pool 50, floor 0.0 |
| Chunking | size 500, overlap 75, min size 200 |
| Retrieval | top-k 5, rrf_k 60, candidates 50, sub-query quota 0 |
| Retry budget | 1 |
| Gold set | 61 items: 51 answerable, 10 unanswerable |
| Judged sample | 15, round-robin across the answerable slices |
| Lesson fixture | `eval/rag/fixtures/lesson.jsonl`, SHA-256 `de4e373b1acf`, judged sample 30 |
| Multi-turn fixture | `eval/rag/fixtures/multiturn.jsonl`, SHA-256 `1a86ba5c554d` |
| Lesson settings | top-k 3, cosine floor 0.58, fallback on, persona on |
| Packs | Charms 1.0.0 `12e1ee2fe077a004`, DADA 1.0.0 `e7139cbcc23eaa5c`, Herbology 1.0.0 `da6804d846814ec9`, Potions 1.0.0 `bc75045e02412ffe`, Transfiguration 1.0.0 `81c6cd2c91cb975f` |
| Index text hash | `aca4c57462d449f5` |

## Why

#340 adds a reviewed voice schema to the persona card. `tone` and `pacing`
default to the shared spine and a card may override either; `humour`,
`signature`, `pet_peeve` and two or three `examples` are optional per-card
fields. `Persona.voice_lines()` now builds the identity, register and stance
lines for the answer, lesson, practice and feedback prompts, and practice and
feedback append `Persona.answer_suffix()` to their task system prompts.

The four shipped cards and the DADA seed carry no optional voice fields, so
`voice_lines()` emits exactly the pre-#340 lines. The answer and lesson prompts
are byte-identical, which is why both runs reproduce the #339 numbers. The
practice and feedback prompt change is not exercised by either harness; the
voice conformance suite is #342. After the reviewer pass, practice and feedback
compose the voice themselves instead of appending the answer suffix, and
pack-backed practice grounds on lesson notes rather than book excerpts; that
keeps the answer and lesson prompts unchanged.

## Retrieval

| Slice | n | Hit@5 | Recall@5 | MRR |
|---|---:|---:|---:|---:|
| overall | 51 | 0.76 | 0.65 | 0.51 |
| multi_part | 9 | 0.67 | 0.46 | 0.46 |
| named_reference | 8 | 1.00 | 1.00 | 0.78 |
| simple | 34 | 0.74 | 0.62 | 0.46 |

## Abstention

| Slice | Refused | Rate |
|---|---:|---:|
| overall | 10/10 | 1.00 |
| near_miss_unanswerable | 5/5 | 1.00 |
| off_topic | 5/5 | 1.00 |

## Generation (judged sample)

| Slice | n | EM | F1 | Judge correct | Faithful |
|---|---:|---:|---:|---:|---:|
| overall | 15 | 0.00 | 0.31 | 12 | 12/15 |
| simple | 5 | 0.00 | 0.29 | 5 | 5/5 |
| named_reference | 5 | 0.00 | 0.28 | 5 | 5/5 |
| multi_part | 5 | 0.00 | 0.36 | 2 | 2/5 |

Judge buckets: 12 correct, 3 partial, 0 wrong. Grounded 12/15. 0 answers in the
sample abstained.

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

## Reading

- The corpus run matches the pinned baseline: Hit@5 0.76, F1 0.31, faithful
  12/15, abstention 10/10. The one F1 move is the known judge noise in the
  simple slice (-0.005) and stays inside the gate.
- The RAG run reproduces #339 exactly. The answer and lesson prompts are
  byte-identical to the pre-#340 text because the four cards and DADA set no
  optional voice fields, so the citation-recall and faithfulness moves are the
  same recorded judge noise, not a #340 effect.
- The practice and feedback prompt change is not covered by either harness. The
  deterministic tests assert the persona suffix reaches both nodes, that a
  prompt carries one identity, and that pack-backed practice names lesson notes
  instead of book excerpts; #342 extends the persona conformance eval to the
  generated paths.
- No baseline was re-pinned; the gates compare against the existing baselines.

## Reproduce

```
uv run python scripts/run_eval.py
uv run python scripts/run_eval.py --check
uv run python scripts/run_rag_eval.py
uv run python scripts/run_rag_eval.py --check
uv run python scripts/measure_explicit_modes.py --check
```

## Raw summary

Corpus:

```text
gold: 61 items (51 answerable, 10 unanswerable)
config: pinned
generator: openrouter/qwen/qwen3-30b-a3b-instruct-2507
judge: openrouter/deepseek/deepseek-v4.1-flash-1017
reranker: bedrock

retrieval
  overall                n=51  Hit@5=0.76 Recall@5=0.65 MRR=0.51
  multi_part             n=9   Hit@5=0.67 Recall@5=0.46 MRR=0.46
  named_reference        n=8   Hit@5=1.00 Recall@5=1.00 MRR=0.78
  simple                 n=34  Hit@5=0.74 Recall@5=0.62 MRR=0.46

retrieval diagnostics
  overall                n=51  dense=0.76 sparse=0.68 pool=0.81 lift=0.87 loss=0.13 near=0.06
  multi_part             n=9   dense=0.80 sparse=0.76 pool=0.91 lift=0.67 loss=0.33 near=0.00
  named_reference        n=8   dense=1.00 sparse=1.00 pool=1.00 lift=1.00 loss=0.00 near=0.00
  simple                 n=34  dense=0.69 sparse=0.58 pool=0.75 lift=0.89 loss=0.11 near=0.09

abstention
  overall                10/10 (1.00)
  near_miss_unanswerable 5/5 (1.00)
  off_topic              5/5 (1.00)

generation (judged sample)
  overall                n=15  answered=15  abstained=0   EM=0.00 F1=0.31 faithful=12/15 (0.80) judge correct=12 partial=3 wrong=0 grounded=12 judge_parse=0 faithful_parse=0
  multi_part             n=5   answered=5   abstained=0   EM=0.00 F1=0.36 faithful=2/5 (0.40) judge correct=2 partial=3 wrong=0 grounded=2 judge_parse=0 faithful_parse=0
  named_reference        n=5   answered=5   abstained=0   EM=0.00 F1=0.28 faithful=5/5 (1.00) judge correct=5 partial=0 wrong=0 grounded=5 judge_parse=0 faithful_parse=0
  simple                 n=5   answered=5   abstained=0   EM=0.00 F1=0.29 faithful=5/5 (1.00) judge correct=5 partial=0 wrong=0 grounded=5 judge_parse=0 faithful_parse=0

novel entities: 0/15 answers (0.00), tokens: none

wrote /Users/tc/Documents/Github/owl-online/eval/results/20261203T221041Z.csv
```

RAG:

```text
run_id: 20261203T222611Z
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
wrote /Users/tc/Documents/Github/owl-online/eval/results/rag-20261203T222611Z.json
```
