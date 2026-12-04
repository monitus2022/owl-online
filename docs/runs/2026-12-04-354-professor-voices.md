# Run record: #354 differentiated professor voices

- Date: 2026-12-04
- Run ids (reproducibility rerun): `20261204T093515Z`, `20261204T094715Z`
- Ticket: #354 (five professor voice cards and scripted variants)
- Config: `rag-eval`
- Baseline: `rag-20261113T082614Z` (`eval/results/rag-baseline.json`)
- Artifacts: `eval/results/rag-20261204T093515Z.json`, `eval/results/rag-20261204T094715Z.json` (local, gitignored)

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
| Persona cards | Charms, Potions, Transfiguration and Herbology at `authoring-v4`; DADA unchanged |
| Packs | Charms 1.0.0 `12e1ee2fe077a004`, DADA 1.0.0 `e7139cbcc23eaa5c`, Herbology 1.0.0 `da6804d846814ec9`, Potions 1.0.0 `bc75045e02412ffe`, Transfiguration 1.0.0 `81c6cd2c91cb975f` |
| Index text hash | `aca4c57462d449f5` |

## Why

#354 writes and publishes the four non-DADA voice cards. Each card now carries
its own `tone`, `pacing`, `stance`, `humour`, `signature`, `pet_peeve` and two
or three reviewed `examples`, plus a greeting and personal reply written in that
professor's voice. The abstention refusal, policy meta topics, school facts and
boundaries stay shared with the spine; DADA is unchanged as the anchor.

This run measures the lesson path because the persona preamble now carries the
per-card voice lines and examples for the four non-DADA rooms. The corpus path
is unchanged: `run_eval.py --check` still passes against its pinned baseline.

## RAG metrics

| Metric | Baseline | Shipped | Delta | Gate |
|---|---:|---:|---:|---|
| Lesson selection precision@3 | 0.6405 | 0.6405 | 0.00 | pass |
| Lesson selection recall@3 | 0.9660 | 0.9660 | 0.00 | pass |
| Lesson scope accuracy | 0.9839 | 0.9839 | 0.00 | pass |
| Lesson citation recall | 0.9615 | 0.9712 | +0.0096 | pass |
| Lesson false refusal | 0.0000 | 0.0000 | 0.00 | pass |
| Lesson abstention accuracy | 1.0000 | 1.0000 | 0.00 | pass |
| Lesson citation validity | 1.0000 | 1.0000 | 0.00 | pass |
| Lesson source hash | 1.0000 | 1.0000 | 0.00 | pass |
| Lesson faithfulness | 4/30 (0.1333) | 5/30 (0.1667) | +0.0333 | pass |
| Lesson length violations | 11 | 16 | +5 | reported, not gated |
| Lesson mean words | 198.8462 | 206.0000 | +7.1538 | reported, not gated |
| Multi-turn query accuracy | 1.0000 | 1.0000 | 0.00 | pass |
| Multi-turn mode accuracy | 0.8889 | 0.8889 | 0.00 | pass |
| Multi-turn citation accuracy | 0.5758 | 0.5758 | 0.00 | pass |
| Multi-turn false refusal | 0.0909 | 0.0909 | 0.00 | pass |
| Multi-turn comparison accuracy | 0.1667 | 0.1667 | 0.00 | pass |
| Context contamination | 0 | 0 | 0 | pass |

## Routing gates

| Gate | Result |
|---|---|
| `scripts/measure_routing.py` | PASS: 0 policy leaks, 0 authority bleed, 0 false abstain, 0 fact mismatch, 0 over-clarify, 0 abstain misroute, 0 lesson misroute, 0 lesson false refusal; 4 teaching residuals (`abs-006`, `abs-019`, `abs-023`, `abs-024`) |
| `scripts/measure_subject_routing.py` | PASS: same zero counts plus 0 fixture fact-id errors; 5 cross-subject teaching residuals (`chr-009`, `dad-009`, `her-009`, `pot-009`, `tra-009`) |
| `scripts/measure_paraphrase_routing.py --check` | PASS |
| `scripts/measure_explicit_modes.py --check` | PASS |
| `scripts/author_persona.py check --strict` | pass |

## Reading

- The lesson path keeps its selection, scope, false-refusal, citation validity
  and source-hash results. Citation recall improves by 0.0096, inside the noise
  band and above the baseline.
- Faithfulness moves from 4/30 in the pinned baseline to 5/30 here, so the gate
  passes. It is 3/30 (0.10) below the #340 accepted run, which recorded 8/30 on
  the same fixture and is outside the 0.05 band. The lesson preamble did change
  in this ticket, so the cause is not isolated. A second identical run
  reproduced 5/30 exactly; the generator is temperature 0 and the judge cache is
  keyed by (model, input), so that rerun is a reproducibility check, not a
  measure of judge variance. #342 should confirm the conformance result.
- Length violations rise from 11 to 16 and mean words from 199 to 206. The
  richer preamble adds a short voice block and examples for the four rooms, so
  the model writes slightly longer lessons. This is reported, not gated; #342
  should watch it in the conformance run.
- DADA is the anchor and its card did not change, so the DADA lesson and answer
  prompts are unchanged. The corpus `--check` passes.
- The scripted greeting and personal replies are now card-specific; the abstain
  refusal remains byte-identical across the four cards, and the policy, school
  and boundary copy is unchanged.

## Reproduce

```
uv run python scripts/run_rag_eval.py
uv run python scripts/run_rag_eval.py --check
uv run python scripts/run_eval.py --check
uv run python scripts/measure_routing.py
uv run python scripts/measure_subject_routing.py
uv run python scripts/measure_paraphrase_routing.py --check
uv run python scripts/measure_explicit_modes.py --check
uv run python scripts/author_persona.py check --strict
```

## Raw summary

```text
run_id: 20261204T093515Z
config: rag-eval
generator: openrouter/qwen/qwen3-30b-a3b-instruct-2507
judge: deepseek/deepseek-v4.1-flash-1017
lesson fixture: de4e373b1acf (judged sample 30)
multi-turn fixture: 1a86ba5c554d

lesson
  total=62 answerable=52 unanswerable=10
  selection precision@3=0.6405 recall@3=0.9660
  scope accuracy=0.9839 citation recall=0.9712
  false refusal=0.0000 abstention accuracy=1.0000
  citation validity=1.0000 source hash=1.0000
  mixed n=1 scope=1.0000 citation=1.0000 false refusal=0.0000
  off-pack n=1 scope=1.0000 citation=1.0000 false refusal=0.0000
  mean words=206 max=291 at-or-over-limit=16
  judged=30 faithfulness=0.1667

multi-turn
  conversations=17 turns=36
  query accuracy=1.0000 mode accuracy=0.8889
  citation accuracy=0.5758 false refusal=0.0909
  abstention accuracy=1.0000
  referral target accuracy=0.0000 comparison accuracy=0.1667
  context contamination=0

errors: 0
wrote /Users/tc/Documents/Github/owl-online/eval/results/rag-20261204T093515Z.json
```

The second run (`20261204T094715Z`) printed the same values, including
`citation recall=0.9712`, `judged=30 faithfulness=0.1667`, `mean words=206` and
`at-or-over-limit=16`, and wrote
`eval/results/rag-20261204T094715Z.json`.
