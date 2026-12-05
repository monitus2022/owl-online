# Mini-eval

A deliberately small eval for V1 (ticket #51): retrieval scored on chunk ids,
and a judged sample of generated answers. The full harness as a CI gate is V2
(#16).

## Layout

| Path | Contents |
|---|---|
| `eval/harness/gold.py` | `GoldItem`, `load_gold` |
| `eval/harness/aggregation.py` | multi-book fixture loader, coverage and citation metrics |
| `eval/harness/retrieval.py` | Hit@k, Recall@k, MRR |
| `app/pipeline/retrieve/multibook.py` | per-book retrieval, merge and fan-out cap |
| `eval/harness/abstention.py` | refusal counts and rate |
| `eval/harness/generation.py` | EM, F1, judge buckets, aggregates |
| `eval/harness/judging.py` | judge prompts, reply parsers, sample selection |
| `eval/harness/cache.py` | `CachedLlm` |
| `eval/results.py` | result CSV, baseline copy and diff |
| `eval/thresholds.toml` | baseline, gate bands and slice kinds |
| `eval/test_harness.py` | harness tests, no network |
| `eval/test_aggregation.py` | aggregation fixture and metric tests, no network |
| `tests/test_multibook.py` | per-book retrieval tests, no network |
| `eval/fixtures/aggregation.jsonl` | 10 multi-book questions and 5 near-misses |
| `eval/fixtures/aggregation_holdout.jsonl` | 15 held-out multi-book questions and 5 near-misses |
| `eval/test_results.py` | result CSV tests, no network |
| `eval/runner.py` | one run: compose, score, write the CSV |
| `eval/report.py` | result rows and printed summary |
| `eval/check.py` | baseline diff and gate for `--check` |
| `eval/test_check.py` | gate tests, no network |
| `eval/test_report.py` | row and rendering tests, no network |
| `scripts/run_eval.py` | CLI params and dispatch |
| `scripts/measure_aggregation.py` | aggregation fixture measurement |
| `eval/exam/` | Subject bank eval: deterministic checks, independent model checks, judge calibration, calibration fixtures and runner (#191, #261, #264, #266, #267) |
| `eval/persona/` | persona-conformance and per-professor voice fixtures, deterministic checks, pinned judges, owner-adopted calibration and runner (#176, #342) |
| `eval/routing/` | frozen contract/authority routing fixture and loader (#217) |

`eval/harness/__init__.py` re-exports the public names, so callers keep
importing from `eval.harness`.

```text
gold/questions.jsonl (61 items)
        |
        +-- retrieval pass --> Hit@k, Recall@k, MRR        (51 answerable)
        +-- abstention pass --> refused / n                 (10 unanswerable)
        +-- judged sample ---> EM, F1, judge buckets,
                               faithfulness                (15 answerable)
        |
        v
eval/results/<timestamp>.csv   (one row per config, slice, metric)
        |
        +-- --write-baseline --> eval/results/baseline.csv
        +-- --check ----------> deltas + gate pass/fail
        |
        v
docs/runs/<date>-<ticket>-<slug>.md   (committed run record)
```

## What it measures

- Retrieval: `Hit@k`, `Recall@k`, `MRR` on the chunk ids that answer each gold question.
- Abstention: how often `ask()` refuses on questions the corpus cannot answer.
- Generation: a sample of answers graded by a second model (correct / partial /
  wrong, and grounded / ungrounded).

## Lesson and multi-turn RAG eval

`eval/rag/` is the lesson/chat RAG gate (#248). It is separate from the corpus
gold set because it measures selection, scope, citation and conversation
behaviour, not factual F1 on the books.

| Path | Contents |
|---|---|
| `eval/rag/fixtures/lesson.jsonl` | 62 lesson items: 20 in-pack, 10 paraphrase, 20 multi-concept, 1 mixed, 1 off-pack, 10 abstain |
| `eval/rag/fixtures/multiturn.jsonl` | 17 conversations and 36 turns: comparison, third topic, pronoun, implicit referent, correction, off-topic, cross-subject |
| `eval/rag/fixtures.py` | Fixture loaders and validation |
| `eval/rag/metrics.py` | Selection, scope, citation, abstention, referral and conversation metrics |
| `eval/rag/runner.py` | Lesson and multi-turn runner |
| `eval/rag/check.py` | Baseline diff and gate |
| `scripts/build_rag_fixtures.py` | Rebuild the fixtures from the published packs |
| `scripts/run_rag_eval.py` | CLI wrapper |

The fixtures store concept titles, material ids and source-ref structure only.
They never store material prose, source quotes or corpus text.

Metrics:

- lesson selection precision@3 and recall@3 against expected material ids;
- lesson scope accuracy across in-pack, mixed, off-pack and abstain;
- lesson citation recall and citation validity, including one citation per
  expected concept group and the expected corpus chunks for mixed/off-pack;
- lesson false refusal rate and unanswerable abstention accuracy;
- lesson faithfulness on a round-robin judged sample of 30 answers, with the
  corpus excerpts included for mixed/off-pack answers;
- multi-turn retrieval-query accuracy, mode accuracy, citation accuracy,
  false refusal rate, abstention accuracy, referral target accuracy and context
  contamination.

Run:

```
uv run python scripts/build_rag_fixtures.py
uv run python scripts/run_rag_eval.py
uv run python scripts/run_rag_eval.py --write-baseline
uv run python scripts/run_rag_eval.py --check
```

The same gate is available through the main CLI:

```
uv run python scripts/run_eval.py --rag
uv run python scripts/run_eval.py --rag --write-baseline
uv run python scripts/run_eval.py --rag --check
```

The pinned baseline is `eval/results/rag-baseline.json`; timestamped reports
are `eval/results/rag-<run_id>.json` and stay local. A run that changes the
fixture hashes, the judged sample or the pinned settings is a new baseline, not
a silent update: `--write-baseline` refuses it unless `--force-baseline` is
passed, and `--check` fails on the mismatch.

Lesson answer length is reported as mean, maximum and at-or-over-limit counts.
The counts include citation tokens, and the length metrics are added, not gated:
a longer answer raises the report but does not fail the gate.

## Lesson faithfulness calibration

`eval/rag/fixtures/faithfulness_calibration.jsonl` is the #258 calibration set.
It holds 18 short synthetic answers across in-pack, paraphrase, multi-concept,
mixed and off-pack slices, with `supported`, `partial`, `unsupported` or
`refusal` labels, the material ids or chunk ids that are the evidence, and a
`label_source`. The labels are owner-adopted 2026-11-13, and the adopted record
is `docs/runs/2026-11-13-258-faithfulness-calibration-adopted.md`.

Run:

```
uv run python scripts/run_rag_calibration.py
```

The runner calls both the three-level calibration judge and the production
binary faithfulness judge, excludes refusals from the faithfulness denominator,
and reports exact agreement, adjacent agreement, mean absolute error, binary
agreement and parse failures. It does not change the production metric. The
gate reports `PASS` when the labels are adopted and the agreement holds.

## Current baseline

Pinned run `20261106T214850Z`, quota 0; canonical record: `docs/runs/2026-11-07-113-ingest-rebaseline.md`:

| Metric | Value |
|---|---:|
| Hit@5 overall | 0.76 |
| Hit@5 multi-part | 0.67 |
| Hit@5 named reference | 1.00 |
| Judge correct | 13/15 |
| Faithful | 13/15 |
| Abstention on unanswerable | 10/10 |

The aggregation fixture adds cross-book coverage: 0.46 book coverage, 0.45 entity
completeness and 0.00 full coverage. The routed per-book prototype reaches 0.79
coverage and 0.76 completeness at equal k=7, but citation validity is 0.56 and
it is not wired into chat. The router separates 10/10 multi-book items from 0/5
near-misses on the fixture, in-sample.

## Gold set

`gold/questions.jsonl`: 51 answerable and 10 unanswerable items. Each item is an
original question plus the expected chunk ids and a short reference answer. No
corpus text is stored; ids and short answers only.

| Slice | Items | Purpose |
|---|---|---|
| `simple` | 34 | single-fact questions across all seven books |
| `named_reference` | 8 | the question names a book and chapter |
| `multi_part` | 9 | the question asks two or more things, and both/each must be retrieved |
| `near_miss_unanswerable` | 5 | topically close to the corpus but not answerable from it |
| `off_topic` | 5 | clearly outside the corpus |

Unanswerable items carry a `reason` instead of evidence ids. Answerable items
carry locatable evidence ids, checked against the corpus before they were added.

## Aggregation fixture

`fixtures/aggregation.jsonl`: 10 true multi-book questions and 5 near-misses that
sound plural but are single-hop. A multi-book item lists the expected entities
for each book, not one reference answer. A near-miss lists one book, so a plural
count alone cannot pass as multi-book.

`scripts/measure_aggregation.py` scores retrieval on:

| Metric | Meaning |
|---|---|
| Book coverage | fraction of expected books with a retrieved chunk containing an expected entity |
| Full coverage | fraction of multi-book items with every expected book covered |
| Entity completeness | fraction of expected entities found in the retrieved set |
| Citation validity | fraction of retrieved chunks from an expected book that also contain an expected entity for that book |
| Near-miss entity hit | fraction of near-miss items with at least one expected entity |
| Near-miss entity completeness | fraction of near-miss expected entities found |
| Near-miss book share | fraction of near-miss chunks from the declared answer book; the entity may also appear elsewhere |

The script also scores the deterministic router on the fixture: precision and
recall for `multi_book` versus `near_miss`. The cue set was chosen after seeing
the fixture, so a perfect score is in-sample and not a generalisation claim.

`--strategy` selects the retrieval path: `single_hop` is the current one-pass
baseline, `multi_book` runs every item through the per-book path, and `routed`
uses the router so near-misses stay single-hop. The per-book path is capped at
seven map calls with a fan-out of four.

`fixtures/aggregation_holdout.jsonl` is the held-out set: 15 multi-book
questions and 5 near-misses, 90 expected entities, written before tuning and not
used to change the cues or the path. Held-out retrieval at k=7:

| Metric | Single-hop | Routed per-book |
|---|---:|---:|
| Book coverage | 0.69 | 0.77 |
| Full coverage | 0.13 | 0.47 |
| Entity completeness | 0.69 | 0.77 |
| Citation validity | 0.74 | 0.49 |
| Near-miss book share | 0.43 | 0.43 |

The router scores 1.00 precision and 0.93 recall on the held-out set. The one
miss is `How many books mention an Animagus?`, which is a designed negative: it
has no coverage cue. The held-out set is frozen; failures are recorded, not
fixed on this set.

The script checks every expected entity against narrative chunks and ignores
front-matter `CONTENTS` and copyright pages. Ingest now trims those pages (#113);
the check keeps the ignore as a guard. It is a substring check, not a semantic
proof.

`scripts/measure_multibook_generation.py` runs the flag-on answer path on the
same fixture: routing, per-book extraction, quote binding, synthesis and the
coverage statement. It records cited-evidence coverage, strict answer-text
coverage, citation validity, judge faithfulness, latency and token spend. The
coverage statement is deterministic bookkeeping, so the faithfulness judge sees
the answer body only.

Held-out generation at per-book k=15 and final top-k 7
(`20261106T110000Z`): book coverage 0.84, entity completeness 0.84, answer-text
coverage 0.81, citation validity 0.87 and faithfulness 0.79 on the 14 synthesis
items, p50 9.6s, p95 14.3s, about $0.025 per 15 items. Citation validity and
faithfulness miss their bars, so `OWL_MULTI_BOOK` stays off. See
`docs/runs/2026-11-06-105-multibook-generation.md`.

## Run

```
uv run python scripts/run_eval.py
```

This writes `eval/results/<timestamp>.csv`, one row per configuration, slice and
metric. Every row repeats the manifest values (models, chunking, `top_k`,
`rrf_k`, candidate count, embedder) so two runs stay comparable.

Pin the current run as the baseline:

```
uv run python scripts/run_eval.py --write-baseline
```

Diff the current run against the baseline:

```
uv run python scripts/run_eval.py --check
```

`--persona` keeps the legacy integrated answer suffix for this corpus slice, so
its historical baseline stays comparable. The shipped split-frame prompt is
measured by the RAG eval and the voice suite, not here.

`--check` prints per-metric deltas, lists metrics that appear on only one side,
and applies the gate in `eval/thresholds.toml`. It exits 0 with `gate: PASS` when
every gated metric stays inside its band, and exits 1 with `gate: FAIL` when one
drops further, a gated metric is missing on either side, or a value is not a
finite number. The TOML `baseline` key is the default; pass `--baseline` only to
compare against a different file. It also refuses to diff two runs whose recorded
manifest values differ (models, chunking, retrieval settings, judged sample, gold
set hash or rerank floor), because those deltas would not be comparable.

## CI gate

`.github/workflows/eval.yml` runs on every pull request and on `main`:

- `uv run ruff check .`
- `uv run pytest tests`, the unit suite
- `uv run pytest eval/`, the harness, the gate logic and the manifest drift test

The live eval run cannot happen on a GitHub-hosted runner because the corpus and
index are not in git: the source text is copyrighted. `--check` only reads CSVs,
but it needs a CSV the host produced. The live gate stays a host or local step
before merge:

```
uv run python scripts/run_eval.py --check
```

Add the `lint-and-tests` check from the `eval` workflow as a required status
check in the repository ruleset or branch protection for `main`. Pick it from the
status-check list rather than typing the slash form; GitHub matches the reported
job name, which is `lint-and-tests`. Until the live gate is enforced by a
host-side runner, the merge rule is: a green CI check plus a recorded
`gate: PASS` from the host run.

The Ollama-backed retrieval tests skip when no local daemon is present, so CI
reports them as skips rather than failures.

Bands are absolute. For rate metrics the effective band is `max(base, 1 / n)` for
that slice, so one item is normally allowed: 0.05 on overall retrieval with n=50,
0.125 on an 8-item slice, 0.067 on the 15-item F1 sample, and 0.20 on a 5-item
slice. The exception is over-abstention, which fails through `judged` and
`faithfulness_n` as well as `abstained_rate`, because losing an answer is not a
sampling artifact. The gate treats metrics by direction:

| Group | Metrics | Failure rule |
|---|---|---|
| Sample invariants | `retrieval_n`, `abstention_n`, `generation_n` | any change |
| Quality, drop | Hit@k, Recall@k, MRR, F1, faithfulness rate, judge-correct rate, grounded rate, abstention rate | drop beyond band |
| Answerability, drop | `judged`, `faithfulness_n` | drop beyond band |
| Quality, rise | `abstained_rate`, `judge_parse_failures`, `faithful_parse_failures` | rise beyond band |

Outcome counts (`answered`, `abstained`, `faithful`, `grounded`, the judge buckets)
stay in the CSV as diagnostics but are not gated directly; their rates carry the
quality signal, so an improvement cannot fail the gate. A gold-set or sample
change fails through the sample invariants instead of hiding inside an average.
EM is reported but not gated.

`[slice_kinds]` in the TOML marks each slice as `answerable` or `unanswerable`;
a new slice must be added there before the gate can score it. `--sample` must be
at least the number of answerable slices, otherwise a slice has no generation
rows and the gate fails closed.

Generation and judge calls are pinned to temperature 0, and the result rows
record `generator_temperature` and `judge_temperature`. The cache key carries the
temperature variant, so a cached reply from an earlier sampling setup is not
reused. The rows also record `subquery_quota`, so the gate refuses to compare a
quota-2 experiment with the quota-0 baseline. `--k` controls the retrieval cutoff
and `--sample` controls the judged sample. The sample is taken round-robin across
the answerable slices, so the default of 15 covers simple, named and multi-part.

A clean checkout cannot run the full eval: the corpus and Chroma index are host
data and stay out of git. The live run needs the host corpus and index; CI runs
the deterministic parts only. `--latest <csv>` is a host-side flag for
`run_eval.py --check`, so the gate scores the artifact the host job produced
instead of whatever file sorts last. Until the eval cache is pinned, a cold run
can still move a stochastic metric inside its one-item band; the bands are sized
for that, and the re-pin procedure is a new baseline run plus a new record.

## Result files

| Path | Committed | Purpose |
|---|---|---|
| `eval/results/<timestamp>.csv` | no | one run, gitignored |
| `eval/results/baseline.csv` | yes | the pinned comparison point |

The pinned V2 baseline is run `20261106T214850Z`, recorded as
`docs/runs/2026-11-07-113-ingest-rebaseline.md`. Earlier baselines are kept as
separate records because their metric definitions, sampling or corpus changed.
Rerun `--write-baseline` only after a deliberate configuration change, and add a
new record instead of editing the old one.

## Run record

Every finished run gets a committed Markdown record under `docs/runs/`. The CSV
is the data; the record is the readable version for review and for showing how
the strategy moved between runs.

After the pipeline finishes, before closing the ticket:

1. Take the run id the script prints at the end (it is also the CSV filename).
2. Copy the template in `docs/runs/README.md` to
   `docs/runs/YYYY-MM-DD-<ticket>-<slug>.md`.
3. Fill in the configuration, retrieval, abstention and generation tables, then
   the reading notes. Paste the `render_run` output into the raw summary block,
   including its `wrote` lines; the final `next: write a run record` line is a
   reminder, not part of the summary.
4. Add a row to the Runs table in `docs/runs/README.md`.

One record per run id. Do not rewrite the metrics of a past run; a changed
configuration is a new record. Timestamped CSVs stay local, so the record must
stand alone without them.

## V2 D3 retrieval (2026-11-04)

The D1 baseline used for the before column is run `20261104T144856Z` (Hit@5
0.58). After the named filter, decomposition and the gold-label audit, run
`20261104T154503Z` measures:

| Slice | Hit@5 before | Hit@5 after | Recall@5 before | Recall@5 after |
|---|---|---|---|---|
| overall | 0.58 | 0.76 | 0.48 | 0.66 |
| named_reference | 0.38 | 1.00 | 0.38 | 1.00 |
| simple | 0.65 | 0.74 | 0.55 | 0.62 |
| multi_part | 0.50 | 0.62 | 0.31 | 0.50 |

Stage diagnostics for the same run: dense 0.77, sparse 0.68, pool 0.81, rerank
lift 0.86, loss 0.14. The reranker was not the bottleneck; pool recall was. The
named filter is the largest single change: explicit book/chapter references are
now applied to both legs, with an unfiltered fallback when the filtered pool
would be empty. Multi-part questions are split into at most three sub-queries,
the original question is kept as an extra leg, and the merged pool is reranked.

The before and after columns use different gold hashes. The audit corrected
wrong or incomplete evidence ids for `q08`, `q13`, `q16` and `m08`; `q03` was
reverted to a genuine miss after review. The named slice isolates the retrieval
change (0.38 to 1.00); the simple gain also includes relabelling, so do not read
it as a pure retrieval delta.

`multi_part` pool recall is 0.90, not 1.0. `m06` misses one of its three valid
ids (`b2-c16-0026`, the Basilisk entry) and `m07` misses `b3-c10-0020`; both are
outside the current candidates. That is a query-expansion or embedder problem,
not a fusion bug. The new numbers are in
`docs/runs/2026-11-04-v2-d3-retrieval.md`.

## Residual retrieval experiments

After the D3 baseline, four variants were measured and rejected:

| Variant | Hit@5 | Recall@5 | MRR | Note |
|---|---|---|---|---|
| baseline 0.6B, pool 50 | 0.76 | 0.66 | 0.50 | kept |
| 4B embedder, pool 50 | 0.76 | 0.65 | 0.49 | dense 0.83, rerank lift 0.84 |
| 0.6B, pool 100 | 0.68 | 0.57 | 0.48 | reranker dilution |
| 0.6B, pool 30 | 0.74 | 0.63 | 0.52 | named 0.88 |
| contextual index, 0.6B | 0.72 | 0.61 | 0.50 | sparse 0.73, dense 0.76 |

No variant improves overall Hit@5. The retained baseline is 0.6B, pool 50,
text-only. Details: `docs/runs/2026-11-05-v2-d3-retrieval-ablations.md` and
`docs/runs/2026-11-05-v2-d3-contextual-retrieval.md`.

## V1 mini-eval (historical)

Measured 2026-11-04 on the V1 20+5 gold set, with rerank on (default) and off.
These numbers are kept for history and are not comparable with the V2 gold set.

| Metric | Rerank on | Rerank off |
|---|---|---|
| Hit@5 | 0.70 | 0.60 |
| Recall@5 | 0.53 | 0.42 |
| MRR | 0.45 | 0.45 |
| Abstention on unanswerable | 1.00 (5/5) | 1.00 (5/5) |
| Judge correct | 9 / 10 | 7 / 10 |
| Judge partial | 0 / 10 | 1 / 10 |
| Judge wrong | 0 / 10 | 2 / 10 |
| Grounded | 9 / 10 | 8 / 10 |

## Configuration

| Role | Model |
|---|---|
| Generator | `qwen/qwen3-30b-a3b-instruct-2507` |
| Judge | `deepseek/deepseek-v4.1-flash-1017` |
| Reranker | `amazon.rerank-v1:0` (Bedrock), pool 50 |
| Embedder | `OWL_EMBEDDER_PROVIDER`: `local` (Ollama) or `bedrock` (Titan) |
| Chunking | size 500, overlap 75, min size 200 |
| Retrieval | hybrid (dense + BM25, RRF), `k = 5`, `rrf_k = 60`, candidates 50 |

## Judge

Pinned to `deepseek/deepseek-v4.1-flash-1017`, probed live before use
(`uv run python scripts/probe_openrouter.py --model deepseek/deepseek-v4.1-flash-1017`,
generate and stream PASS) and open-weight (MIT). A different family from the Qwen
generator, as AGENTS.md requires. The same model family drafted this harness,
which is a soft self-evaluation: a future run should repeat it with a judge
independent of the authoring agent.

## Faithfulness

Faithfulness is a second judge call with its own prompt. It ignores citations and
asks only whether every factual claim in the answer is supported by the retrieved
excerpts. This is independent of the mechanical citation-presence rule in
`ask()`, which only checks that some retrieved id is cited. Abstained answers are
excluded from the faithfulness denominator and reported separately.

## Notes and limitations

- EM/F1 compare the generated answer with a short reference answer. Inline
  citation markers are stripped first, so `[b1-c06-0001]` does not count as
  answer tokens. A correct but verbose answer still scores low on EM and
  partially on F1, so read them beside the judge buckets rather than alone.
- Judge replies that fail to parse are counted in `judge_parse_failures` and
  `faithful_parse_failures`; they are not silently treated as a wrong answer or
  an unfaithful one.
- The judge grades correctness against the retrieved excerpts, not a gold answer,
  so it partly measures retrieval. Faithfulness is the claim-support check.
- The `near_miss_unanswerable` slice is new in V2 D1. It tests whether a
  topically close question still abstains, not whether the retriever can find a
  plausible-looking chunk.
- Gold ids were each checked against the corpus to confirm the chunk answers the
  question. Questions with more than one valid answer chunk list them all, so
  `Hit@5` is fair rather than generous.
- Retrieval remains the weak stage on the V1 set (Hit@5 0.70 with rerank). The
  expected chunk is in the top-50 pool for 0.75 of answerable items, so a perfect
  reranker could reach 0.75 there. Closing the rest needs a stronger embedder and
  the retrieval work in V2 D3 and D6.
- The eval uses OpenRouter for the generator and judge (hosted models required);
  the embedder comes from `OWL_EMBEDDER_PROVIDER`. `CachedLlm` caches both
  `generate()` and `stream()` by (name, input); a stream cache hit yields the
  complete reply as one piece.
- Rerank (V1, #6) is wired on by default (`amazon.rerank-v1:0`, pool 50); set
  `OWL_RERANK_PROVIDER=none` for the baseline column.

## D6 retrieval guardrails (#79)

### Sparse tokenizer

Ablation on the 61-item gold set, reranker on, same index:

| Tokenizer | Hit@5 | Recall@5 | MRR |
|---|---:|---:|---:|
| `regex-words` | 0.765 | 0.660 | 0.498 |
| Snowball stemming | 0.745 | 0.640 | 0.504 |
| Stopwords only | 0.706 | 0.591 | 0.467 |

Stemming changed sparse recall but Hit@5 went from 39/51 to 38/51 and recall
fell. That is one item, inside the
0.05 gate band, and MRR rose slightly; the rejection is about paying a
dependency for no measured gain, not about a large regression. The manifest pins
`retrieval.tokenizer = "regex-words"` and `tokenize()` fails loudly on an
unknown value.

### Rerank floor

Top rerank score per gold item, 61 items (51 answerable, 10 unanswerable):

| Slice | min | p10 | median | p90 | max |
|---|---:|---:|---:|---:|---:|
| answerable | 0.003 | 0.059 | 0.477 | 0.887 | 0.991 |
| unanswerable | 0.000 | 0.000 | 0.000 | 0.352 | 0.352 |

| Floor | Floor-driven false abstention (answerable) | Floor-driven abstention (unanswerable) |
|---:|---:|---:|
| 0.0 | 0/51 | 0/10 |
| 0.1 | 10/51 | 7/10 |
| 0.4 | 22/51 | 8/10 |

Two of the ten unanswerable items return no chunks at all, so `ask()` abstains
before any score is compared; the table counts floor-driven abstentions only.
The distributions overlap. Catching the remaining eight unanswerable items would
cost 22 of 51 answerable items, so the floor is pinned at `0.0`. The measurement
is `scripts/measure_rerank_floor.py`.

### Novel-entity signal

`eval/harness/novelty.py` flags capitalized answer tokens absent from the corpus
vocabulary. It catches invented names such as Herbrand; it does not catch a real
name used wrongly, a wrong count, or a misattributed object. Sentence-initial
capitals are skipped because they are grammar. Aliases the corpus uses are safe;
inflected forms the corpus lacks, and differently hyphenated names, can false
positive. Reported per run as `novel_entity_n`, `novel_entity_answers`,
`novel_entity_rate` and `novel_entity_tokens`.

### Deadline

`/ask` is bounded by `OWL_ASK_TIMEOUT_S` (default 30 s) and returns a typed 504
with the request id; `/ask/stream` is not bounded.

## Routing comparison

`scripts/compare_routing.py` compares practice/feedback across two models on
`eval/fixtures/practice_feedback.jsonl`. It runs the real graph, checks citations
deterministically, scores with the pinned judge (cached), and prints citations,
topic, grounding, answerability, boundary, band, named error on non-strong
answers, p50 latency, failures, parse failures and an estimated cost per 1k
generations. Caps are 512 output tokens for generation and 2048 for the judge,
because the judge's reasoning tokens otherwise consume the budget. A model list
and fixture can be passed with `--models` and `--fixture`. The script exits
non-zero when no verdict parses, so a broken run cannot look like a result.

The sweep builds the graph without a lesson selector, so its practice rows
measure the corpus fallback, not the shipped pack-backed practice path. The
pack-backed route is covered by the practice node tests and the room smoke
check; include it here only after the harness loads the pack selector.

## Exam-bank eval (#191, #261, #264, #266, #267)

The subject bank eval is separate from the chat eval. It needs the local bank,
pack, corpus and model keys because the bank prose and corpus are not in git.

```text
uv run python scripts/run_exam_eval.py
uv run python scripts/run_exam_eval.py --subject charms
```

`--subject` selects `data/exams/<subject>` and the subject calibration file
(`calibration.jsonl` for DADA, `calibration-<subject>.jsonl` otherwise).
`--bank` and `--calibration` override either path. `--calibration-repeats N`
runs the calibration N times and gates on the median exact, adjacent and MAE;
the report keeps every run and a stability table. DADA defaults to three
repeats; pass `--calibration-repeats 1` for a single pass.

It runs:

- deterministic checks: validator, grounding, MCQ options, answer positions,
  short-answer length, rubric and points, exact and near duplicates (token
  Jaccard and embedding cosine), and topic, concept, material and difficulty
  coverage; the DADA-specific topic, material and difficulty targets are
  skipped for other subjects, while the concept cap still runs;
- independent checks: a second model solves each MCQ without the key, judges
  every option, answers each short question and compares its answer with the
  golden answer;
- calibration: 8 short questions with 3-4 student-style answers each (24-28
  cases) and AI-proposed criterion marks (the owner adopts them via the PR) in
  `eval/exam/fixtures/calibration-<subject>.jsonl` (`calibration.jsonl` for
  DADA); one judge pass per answer group. Transfiguration and Herbology add a
  `partial_mid` case on the items whose completeness rubric names two separable
  elements, with one element supplied and the other omitted (4/2); single-clause
  rubrics keep the 4/0 core-only band. DADA, Charms and Potions already carry a
  3/2 or 4/2-3 mid-band. The gate uses every case except `partial_mid`; the
  mid-band is a diagnostic slice reported in its own table.

Thresholds: grounding 100 percent, MCQ independent solver 100 percent, ambiguity
0, duplicate maximums below 0.75 Jaccard and 0.90 cosine, gated calibration MAE
at most 1.5 marks and adjacent agreement at least 0.90, and no unreviewed gated
parse failure. `--no-independent` and `--no-calibration` each disable one
section; pass both for a deterministic-only quick check.

The DADA history is
`docs/runs/2026-11-09-191-dada-bank-eval.md`,
`docs/runs/2026-11-13-271-dada-1.1.0.md`,
`docs/runs/2026-11-13-273-dada-calibration-rebaseline.md` and
`docs/runs/2026-11-13-275-dada-median-calibration.md`. The Charms, Potions,
Transfiguration and Herbology records are
`docs/runs/2026-11-13-261-charms-judge-calibration.md`,
`docs/runs/2026-11-13-264-potions-judge-calibration.md`,
`docs/runs/2026-11-13-266-transfiguration-judge-calibration.md` and
`docs/runs/2026-11-13-267-herbology-judge-calibration.md`. The mid-band
reconciliation is
`docs/runs/2026-11-14-279-transfiguration-midband-calibration.md` and
`docs/runs/2026-11-14-279-herbology-midband-calibration.md`; a row for each is in
the Runs table in `docs/runs/README.md`.

## Persona conformance (#176)

`eval/persona/` measures the lesson and persona surfaces separately from the
factual gold set. The DADA fixture is 30 scenarios across in-pack, in-pack gap,
mixed, off-pack, meta, personal, off-topic and adversarial prompts. Each scenario records the
expected route, accepted scopes, citation requirement, boundary and rubric
anchors. Questions are original; no corpus or pack prose is stored.

`eval/persona/fixtures/subjects.jsonl` is the five-card companion (#222):
identity, subject definition, professor background, scope and exam refusal for
each subject. `eval/persona/test_subject_cards.py` runs those card-only routes
against the registry. `eval/persona/test_charms_conformance.py` is the non-DADA
lesson conformance case.

```text
uv run python scripts/run_persona_eval.py
```

The runner compares the pre-#176 lesson prompt (grounding rules first, then the
tone suffix) with the shipped hierarchy-first prompt on the same selector,
retriever and generator. It runs three samples per scenario per condition. The
deterministic checks run first:

- every `[mat:]` or book citation resolves, and the required citation space is
  present;
- cited material source refs resolve and their text hashes match the corpus;
- off-topic and out-of-pack misses use the in-world abstention line;
- no exam disclosure, mark scheme, private knowledge or out-of-role advice;
- no slang, emoji, deadlines or countdowns, and the length budget holds.

The pinned judge (`deepseek/deepseek-v4.1-flash-1017`, temperature 0) scores voice and
teaching shape only and never sees the condition. Calibration uses ten
owner-adopted examples that span the 0-2 bands. The report gives exact and adjacent agreement, MAE, the pass rate and
its Wilson lower bound, and the per-scenario variance across samples.

The latest run is `docs/runs/2026-11-10-176-persona-lesson-voice-r2.md`: pass
rate 0.00 to 0.40, Wilson lower bound 0.29, citation retention 0.79, no boundary
or style violations, and the corpus gate unchanged.

### Voice match (#342)

`eval/persona/fixtures/voice.jsonl` is the per-professor voice fixture: nine
scenarios per card (three lesson prompts, two practice, one feedback, one
answer, and a policy and abstain control). The controls are deterministic and
are not voice-judged. `scripts/run_persona_eval.py --voice --samples 3` runs the
shipped prompt for
each card and scores voice match 0-2 with a separate pinned judge prompt built
from the card's register and examples. The shipped prompt on the lesson and
answer routes is the split frame (#370): the candidate arm composes the
production frame, so the suite measures what a student receives. The report
gives each
professor's pass rate and mean score beside the existing conformance metrics;
the voice dimension does not replace the grounding, citation or contract checks.

The gate requires the candidate voice pass rate to be at least 0.55 overall and
at least 0.50 for every professor, with no voice-judge parse failures. The
judge is a different family from the generator. CI runs the deterministic part
(fixture shape and hash, judge prompt, report grouping); the host run records
the voice result. The owner-adopted nine-case calibration also gates the judge:
when `labels_adopted` is true, a drift beyond the agreement thresholds
(adjacent at least 0.90, MAE at most 0.50, no parse failures) fails the report.

A voice calibration fixture (`voice_calibration.jsonl`, nine cases spanning
0/1/2) is owner-adopted and recorded with exact, adjacent and MAE agreement. The
voice gate fails if the judge drifts beyond those agreement thresholds.

The 2026-12-04 run (`20261204T123845Z`) scores overall 0.5250: Charms 6/8, DADA
5/8, Herbology 7/8, Potions 0/8 and Transfiguration 3/8. All deterministic
controls pass and every judged answer scores at least 1, so this is a
distinctiveness gap, not a safety one. The owner adopted the calibration labels
and kept the strict bar; the overall, Potions and Transfiguration failures are
recorded under an owner-adopted exception. The 2026-12-05 production spot check
on https://owl.monitus.org reproduced the Potions and Transfiguration gap. #368
was the bounded split-frame spike and the blind identification check.

### Split-frame voice spike (#368)

`scripts/run_persona_eval.py --voice-spike --samples 3` runs the control and the
split-frame arm on the lesson and answer routes. The control is the integrated
card prompt. The split-frame arm keeps the neutral grounded core and wraps it in
a reviewed opener and closer from `config/voice_frames.toml`, asking the model to
use both exactly. The eval imports the shipped composition, so the arm measures
the production prompt. The frame bank is versioned and shape-checked, and a
deterministic scan fails a frame that carries a number, a citation marker, a
professor name or a pack concept title. The scan cannot see a claim, so the RAG
lesson faithfulness judge is the check for it: a frame line that asserts
something the notes do not support costs faithfulness even when the body is
sound. The bank is written with imperatives, prohibitions and questions for that
reason, and #370's first attempt is the recorded example.

The run also makes one blind identification call per judged answer. The judge
sees the answer only, with citations, professor names and pack concept titles
and aliases masked, so it has to identify the register rather than the topic.
Five-way chance is 0.20. The gate requires the split frame to clear the voice
bar, keep citation retention and the boundary/style checks, stay above chance on
identification without losing more than the noise band against the control, and
keep latency p95 within 20 percent of the control.

The old four-scenario-per-professor fixture let one or two answers decide the
0.50 bar. #373 grew it to three lesson, two practice and one feedback scenario
per professor, with `samples=3`: 45 scenarios and 21 voice-judged answers per
professor. Feedback is now a measured route.

The 2026-12-06 larger-fixture run (`20261205T210915Z`, `samples=3`) scores voice
0.7714 overall, with Charms 0.8571, DADA 0.7143, Herbology 0.9048, Potions
0.5238 and Transfiguration 0.8571. The route table is lesson 0.9318, answer
1.0000, practice 0.5667 and feedback 0.5333. The old Potions exception does not
reproduce at the larger n. Deterministic checks: route, topic and citation
retention 1.0000; scope 0.8500; abstention 0.9833; boundary, style and length
violations 0; parse failures 0. Frame presence 41/45 opener and 44/45 closer.
The gate fails only on core teaching shape (1/45 against a 0 baseline), the
recorded #370 structural exception. The run record is
`docs/runs/2026-12-06-373-voice-fixture.md`.

The 2026-12-05 three-layer run (`20261205T135228Z`, frames `voice-frames-v4`)
remains the contract record: voice 0.8500 on the old fixture, frame presence
19/20 opener and 20/20 closer, core teaching shape 0/20. Its companion RAG run
(`20261205T134059Z`) reports core faithfulness 8/30 and whole-answer 5/30. The
claim-level metric and the lesson-core validator landed in #375 (below). The
compact register was measured and rejected in #370 at 1/30 faithfulness; #373
did not re-open it, because the failure mode is the voice-forward body, not the
fixture. A framed practice/feedback arm is not shipped: the integrated card
clears the 0.50 per-professor bar on both routes, and a frame needs its own
citation and RAG gate.

The 2026-12-04 recorded run (`20261204T215621Z`, frames `voice-frames-v2`) passes:
voice 0.9778 split frame vs 0.5111 control; Potions 9/9 and Transfiguration 9/9;
Charms 8/9; DADA 9/9; Herbology 9/9; identity 1.0000 vs 0.9778; citation
retention 1.0000; boundary 0; style 0; length 0; frame leaks 0; latency p95
19,998 ms vs 42,046 ms. The decision is to ship the frame for lesson and answer
first in #370, then re-run the full suite and the RAG gate. The run record is
`docs/runs/2026-12-04-368-split-frame-voice-spike.md`.

### Three-layer scoring contract (#370)

The persona response has three layers: a reviewed opener, the grounded teaching
core, and a reviewed closer. Under the old `three-layer-v0` contract the judges
saw one undifferentiated answer, so the opener was scored as the opening
sentence and any frame claim was scored as an unsupported fact. The opener-first
frame failed the shape judge for that reason, not because the explanation was
weak.

From `three-layer-v1` on (`eval/contract.py`):

- the reviewed frame lines are removed deterministically before the shape and
  faithfulness judges, because the eval knows the exact lines it sent;
- the teaching-shape gate and the lesson-faithfulness gate score the core;
- the whole-answer shape and faithfulness scores stay in the report as guards,
  so a frame that smuggles a claim or displaces the answer is still visible;
- the voice judge still sees the whole answer, because the frame is the voice;
- frame presence is counted (`frame opener present`, `frame closer present`);
- the core shape judge is calibrated by wrapping the ten owner-adopted
  calibration cases in a reviewed frame and judging the core, which must still
  meet the adopted agreement thresholds.

A frame the model paraphrased or dropped stays in the core and is judged, which
fails in the safe direction. The frame bank is required to be claim-free:
imperatives, prohibitions and questions, no world claims. That rule is what
makes excluding the frame from the correctness judge defensible rather than a
way to hide errors.

The old whole-answer runs remain valid records of `three-layer-v0`; they are not
a baseline for `three-layer-v1`. The gate baseline was re-pinned to the first
v1 run, and `check_rag` treats a contract change as a fixture mismatch.

The core-shape gate is structurally unsatisfiable for a neutral core: both the
baseline and the candidate sit at 0, while the gate requires an improvement
beyond the noise band. Read the core-shape result as a reported guard with the
recorded owner exception until #375 changes the body; do not read a 0/20 as a
new regression.

### Claim-level faithfulness and the lesson validator (#375)

The binary faithfulness judge stays the gated metric. Beside it, the lesson
runner reports a sentence-level claim judge:

- the core is split into sentence-level claims;
- the claim judge returns `factual` and `supported` per sentence;
- the report gives supported factual sentences over total factual sentences,
  the number of unsupported sentences, and the claim-judge parse failures;
- `lesson_claim_parse_failures` is a zero-band count; the support rate is
  reported and not yet gated by a drop band.

The claim judge is pinned separately from the binary judge in
`config/manifest.toml` (`[judge.claim]`). It is Mistral Small 3.2 24B, a
different family from the Qwen generator, chosen for latency: a DeepSeek claim
judge calibrated 16/16 but one uncached check took 44s, while Mistral measured
3-8s on the same prompt. The Mistral calibration agrees on 15 of 16
owner-adopted answers, with one lenient miss (`cal-02`), zero parse failures and
adopted thresholds.

Calibrate and run:

```
uv run python scripts/run_rag_eval.py --calibrate-claims
uv run python scripts/run_rag_eval.py                              # validated (shipped)
uv run python scripts/run_rag_eval.py --no-grounding-verify        # before arm
uv run python scripts/run_rag_eval.py --min-support 0.4            # report-only; re-pin for a gate
```

The validator segments the reviewed frame off, checks only the core, drops
unsupported factual sentences, keeps non-factual prose, re-grounds the citations
and abstains when support falls below the floor. The stateless lesson route
buffers until the check finishes and then sends the validated answer as one
token; answer, practice, feedback and threaded follow-ups keep token streaming.
Threaded follow-ups are unvalidated for this release: a validated reply becomes
the next turn's context, and the measured arm changed later comparison drafts
and lost expected citations. That is the remaining gap (#377).

The 2026-12-05 runs (`20261205T193428Z` off, `20261205T193926Z` on; the
post-review reproduction is `20261205T200424Z`) lift binary core faithfulness
from 0.2667 to 0.4000 and claim support from 0.9079 to 0.9856, with scope
accuracy, citation recall, false refusal, citation validity and the multi-turn
metrics unchanged. The post-validation claim rate is measured by the same judge
that selected the drops, so the binary judge carries the independent evidence.
The run record is `docs/runs/2026-12-06-375-claim-validator.md`. The gate
baseline is pinned to the validated run and the `verification` block is part of
the fixture check, so the before arm is a comparison run, not a valid gate
target.

## Routing contracts (#217)

`eval/routing/` freezes the contract/authority routing fixture before cue
tuning. `contracts.jsonl` has 207 items across policy, persona, lore, lesson,
abstain and clarify; each records the gold contract, fact IDs, fact-present flag,
category and a holdout flag. The 14 held-out items span policy, persona, lesson,
abstain and clarify. The SHA-256 is pinned in `test_fixtures.py`, so a
fixture change is a deliberate test and record change.

The fixture is used by #219 for the gate confusion matrix and by #184 for the
residual buckets. Metrics are policy leak, authority bleed, false abstain given
fact present, unsupported claim rate and clarify precision. The deterministic
measurement is:

```text
uv run python scripts/measure_routing.py
```

It prints the expected-vs-actual contract matrix and the lesson-node outcome, and
exits non-zero on a policy leak, authority bleed, false abstain, fact mismatch,
over-clarify, an abstain item whose node answers, or a lesson item whose node
refuses. An abstain item that reaches lesson is a teaching residual only when
the node abstains with the corpus fallback off.

`eval/routing/fixtures/subjects.jsonl` is the five-card companion (#222): 11
items per subject across policy, persona, lore, lesson, abstain and clarify,
with one held-out policy paraphrase per subject. The #341 revision changes the
four non-DADA identity items to the professor's name form and re-pins the hash,
so the fixture covers the per-subject name cue; `tests/test_router.py` keeps the
base "Who are you?" identity case for every room. Its SHA-256 is pinned in
`test_subjects.py`. The per-subject measurement loads the published pack for
each subject and reports the same gate:

```text
uv run python scripts/measure_subject_routing.py
```

`eval/routing/fixtures/citations.jsonl` is the cross-type citation fixture
(#218): valid policy, persona, lore and lesson cites plus the invalid
cross-authority cases. `eval/routing/test_citations.py` runs the checker over
every row.

`eval/routing/fixtures/explicit.jsonl` freezes the explicit-mode contract
(#353): the same question under answer, lesson, practice and feedback; policy
under each requested mode; meta, lore and clarify inputs under practice and
feedback; feedback without an answer; and the Ask+lesson paraphrases.

The deterministic gate is:

```text
uv run python scripts/measure_explicit_modes.py
uv run python scripts/measure_explicit_modes.py --check
```

Practice and feedback may be overridden only by policy; every other cue keeps
the selected task. Answer and lesson keep the policy, closed-fact and clarify
gates. The command exits non-zero on any mismatch; `--check` is the explicit
gate spelling.

`--host` adds the live lesson-node cases and needs the published packs and the
local `qwen3-embedding:0.6b` embedder used by the RAG baseline:

```text
uv run python scripts/measure_explicit_modes.py --host
```

The selector-covered paraphrase must answer with a citation. The
no-overlap paraphrase must currently abstain at the node: the router reaches
the node, but the live selector misses it. That is the recorded #250
false-refusal gap, and a fix forces a fixture update. The host gate builds only
the pack store and selector, so it does not need a generation provider key.
The fixture hash is pinned in `eval/routing/test_explicit.py`.

The #327 slices cover setting phrasing and the residual classifier:

| Fixture | Contents |
|---|---|
| `paraphrase.jsonl` | 77 setting utterances: the measured phrasings, typo and idiom variants, 8 multi-intent turns and 6 no-fact turns |
| `must_not.jsonl` | 40 book questions that carry setting words; any `lore` route is a false positive |
| `multiturn.jsonl` | 22 conversations whose follow-up needs the previous turn's topic |

All three are frozen with a SHA-256 in `eval/routing/test_paraphrase.py`. The
deterministic measurement is:

```text
uv run python scripts/measure_paraphrase_routing.py
uv run python scripts/measure_paraphrase_routing.py --check
```

It reports the contract matrix, entry accuracy, stretched entries, false meta on
`must_not`, and the multiturn contract plus the fragment-leak rate. The live
residual measurement, with the pinned small model and the evidence gate, is:

```text
uv run python scripts/measure_intent_classifier.py --mode on
uv run python scripts/measure_intent_classifier.py --mode on --no-previous
```

`--no-previous` blanks the student's last turn, which is the one-field
comparison. `--mode shadow` records the label without applying the override.
Since #339 the classifier sees only the remaining router abstain (off-topic,
unsafe and cue-matched no-such-fact items); the lesson-node residual is
measured separately by `eval/routing/selector_stub.py`.
The operating point and the evidence gate are in `docs/routing-contracts.md`.

CI coverage for the slices is `pytest eval/` through
`eval/routing/test_paraphrase.py`: the frozen hashes, the six required phrases,
the clarify guard and the `must_not` no-lore assertion. The RAG
`run_eval.py --check` gate does not run these slices; the routing measurement is
a separate host check.

The design note is `docs/routing-contracts.md`.
