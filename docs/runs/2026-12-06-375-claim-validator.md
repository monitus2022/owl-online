# Run record: #375 claim-level faithfulness and the lesson-core validator

- Date: 2026-12-06
- Before run: `20261205T193428Z` (validator off)
- After run: `20261205T193926Z` (validator on, minimum support 0.3)
- Post-review reproduction: `20261205T200424Z` (same numbers; baseline pinned here)
- Claim calibration: 16 owner-adopted cases, Mistral Small claim judge
- Ticket: #375 (claim-level faithfulness and a lesson-core validator)
- Contract: `three-layer-v1`, frames `voice-frames-v4`
- Fixtures: lesson `de4e373b1acf`; multi-turn `1a86ba5c554d`
- Artifacts: `eval/results/rag-20261205T193428Z.json`, `eval/results/rag-20261205T193926Z.json` (local, gitignored)

## What changed

The binary faithfulness judge is unchanged and stays the gated metric. This
ticket adds a second, sentence-level claim judge and a post-generation validator
on the lesson core:

- the claim judge splits the core into sentence-level claims and returns
  `factual` and `supported` for each;
- the metric reports supported factual sentences over total factual sentences,
  unsupported sentences per answer, and judge parse failures;
- the validator drops unsupported factual sentences, keeps non-factual prose,
  re-grounds the citations, and abstains when support falls below the floor;
- the reviewed opener and closer are segmented off before the check and
  reassembled unchanged;
- the stateless lesson route buffers until the check finishes, then sends the
  validated answer as one token. Answer, practice, feedback and threaded
  follow-ups keep token streaming.

## Configuration

| Field | Value |
|---|---|
| Generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.0 |
| Binary judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| Claim judge | `openrouter/mistralai/mistral-small-3.2-24b-instruct`, temperature 0.0 |
| Samples | 30 judged lesson items |
| Lesson fixture | `de4e373b1acf` |
| Multi-turn fixture | `1a86ba5c554d` |
| Validator floor | 0.30 supported factual sentences |
| Embedder | local `qwen3-embedding:0.6b` |
| Packs | Charms 1.0.0, DADA 1.0.0, Herbology 1.0.0, Potions 1.0.0, Transfiguration 1.0.0 |
| Index text hash | as pinned in the report `settings` |

The claim judge is a separate role from the binary faithfulness judge. It is
Mistral Small, a different family from the Qwen generator, and is pinned in
`config/manifest.toml` under `[judge.claim]`.

## Claim calibration

The sixteen non-refusal faithfulness calibration answers were judged at claim
level. An answer labelled supported must have no unsupported factual sentence,
an unsupported answer must have at least one, and a partial answer must have
both.

```
label source: owner-adopted 2026-11-13
items: 16 judged: 16
claim agreement: 0.9375
labels adopted: True
parse failures: 0
disagreements:
  cal-02: label=partial claims=1/1 parse_failed=False
gate: PASS
```

The one disagreement is a lenient miss: for `cal-02` the judge counted only one
factual claim (`1/1`), so the unsupported second claim ("the word alone is
enough") was not extracted. The claim judge is more lenient than
the binary judge, which is why the validator drops fewer sentences and keeps
citation recall intact. The thresholds are adopted at 0.70 agreement and zero
parse failures.

The claim judge's audit is independent of the validator: the calibration answers
are not answers the validator edited. In the after run, the same judge also
selected which sentences to drop, so the post-validation 0.9856 is partly
mechanical; the independent binary DeepSeek judge carries the 0.2667 to 0.4000
improvement.

A DeepSeek claim judge was measured first: 16/16 calibration and a stronger
binary result after validation, but one uncached check took 44s (median about
20s over three calls). It was rejected for the latency budget and is recorded
here as a rejected arm (runs `20261205T185939Z`, `20261205T192041Z`,
`20261205T192529Z`). Mistral Small measured 3.3s, 5.3s and 7.8s on the same
prompt.

## Before and after (lesson, gated contract)

| Metric | Before (off) | After (on) |
|---|---:|---:|
| Core faithfulness (binary) | 0.2667 | 0.4000 |
| Whole-answer faithfulness (guard) | 0.1667 | 0.2000 |
| Claim support rate | 0.9079 | 0.9856 |
| Unsupported claims | 21 | 3 |
| Claim-judged answers | 30 | 30 |
| Claim parse failures | 0 | 0 |
| Scope accuracy | 0.9839 | 0.9839 |
| Citation recall | 0.9808 | 0.9808 |
| False refusal | 0.0000 | 0.0000 |
| Citation validity / source hashes | 1.0000 / 1.0000 | 1.0000 / 1.0000 |
| Mean words / max | 198 / 312 | 191 / 312 |
| Length violations | 14 | 12 |
| Multi-turn citation accuracy | 0.6364 | 0.6364 |
| Multi-turn comparison accuracy | 0.2500 | 0.2500 |
| Multi-turn context contamination | 0 | 0 |
| Errors | 0 | 0 |

The validator improves the binary and claim metrics and leaves every
deterministic metric unchanged. It removes text rather than adding claims, so
the answer gets shorter and the length violations fall.

## Threaded follow-ups

Superseded for threaded turns by `docs/runs/2026-12-06-381-threaded-verify.md`: #381 validates the current turn and keeps the unvalidated draft as context.

Threaded lesson turns are measured unvalidated in this run. A validated reply
becomes the next turn's context, and an arm that validated every turn changed
the drafts for later turns: the DADA comparison lost its Boggart half and one
cross-subject turn abstained. The multi-turn citation accuracy fell from 0.6364
to 0.5758 and comparison accuracy from 0.2500 to 0.1667 in that arm
(`eval/results/rag-20261205T191843Z.json`). The stateless lesson route is
validated and the threaded route keeps its previous behaviour until a
comparison-aware validator can avoid that cascade. This is the remaining gap
(#377), not a hidden pass.

## Gate (metric comparison)

The gate baseline is pinned to the post-review reproduction
(`20261205T200424Z`), so the shipped state is the reference for the next run.
The default eval command runs the validated arm and `--no-grounding-verify`
runs the comparison arm. The before arm is a comparison run, not a valid gate
target: the `verification` block is part of the fixture check, so `--check` on
it reports a fixture mismatch. The block below is the metric comparison against
the pre-#375 baseline; it is not the shipped gate. It ends with `gate: PASS`
because that check did not yet compare the `verification` block.

```
lesson_faithfulness_rate                     0.2667 -> 0.4000 (+0.1333)
lesson_faithfulness_rate_whole               0.1667 -> 0.2000 (+0.0333)
lesson_length_violations                     14.0000 -> 12.0000 (-2.0000)
lesson_mean_words                            198.2115 -> 191.3654 (-6.8462)
added: lesson_claim_judged, lesson_claim_parse_failures,
       lesson_claim_support_rate, lesson_claim_unsupported
gate: PASS
```

`lesson_claim_parse_failures` is a zero-band count for the next run; the claim
support rate is reported beside the binary metric and is not yet gated by a
drop band.

## Printed summary: before `20261205T193428Z`

```
run_id: 20261205T193428Z
config: rag-eval
generator: openrouter/qwen/qwen3-30b-a3b-instruct-2507
judge: deepseek/deepseek-v4.1-flash-1017
lesson fixture: de4e373b1acf (judged sample 30)
multi-turn fixture: 1a86ba5c554d
contract: three-layer-v1

lesson
  total=62 answerable=52 unanswerable=10
  selection precision@3=0.6405 recall@3=0.9660
  scope accuracy=0.9839 citation recall=0.9808
  false refusal=0.0000 abstention accuracy=1.0000
  citation validity=1.0000 source hash=1.0000
  mixed n=1 scope=1.0000 citation=1.0000 false refusal=0.0000
  off-pack n=1 scope=1.0000 citation=1.0000 false refusal=0.0000
  mean words=198 max=312 at-or-over-limit=14
  judged=30 faithfulness=0.2667 whole=0.1667
  claims judged=30 support=0.9079 unsupported=21 parse failures=0
  grounding verify: {'enabled': False, 'claim_judge': 'mistralai/mistral-small-3.2-24b-instruct', 'model': None, 'min_support': None}

multi-turn
  conversations=17 turns=36
  query accuracy=1.0000 mode accuracy=0.8889
  citation accuracy=0.6364 false refusal=0.0606
  abstention accuracy=1.0000
  referral target accuracy=0.0000 comparison accuracy=0.2500
  context contamination=0

errors: 0
```

## Printed summary: after `20261205T193926Z`

```
run_id: 20261205T193926Z
config: rag-eval
generator: openrouter/qwen/qwen3-30b-a3b-instruct-2507
judge: deepseek/deepseek-v4.1-flash-1017
lesson fixture: de4e373b1acf (judged sample 30)
multi-turn fixture: 1a86ba5c554d
contract: three-layer-v1

lesson
  total=62 answerable=52 unanswerable=10
  selection precision@3=0.6405 recall@3=0.9660
  scope accuracy=0.9839 citation recall=0.9808
  false refusal=0.0000 abstention accuracy=1.0000
  citation validity=1.0000 source hash=1.0000
  mixed n=1 scope=1.0000 citation=1.0000 false refusal=0.0000
  off-pack n=1 scope=1.0000 citation=1.0000 false refusal=0.0000
  mean words=191 max=312 at-or-over-limit=12
  judged=30 faithfulness=0.4000 whole=0.2000
  claims judged=30 support=0.9856 unsupported=3 parse failures=0
  grounding verify: {'enabled': True, 'claim_judge': 'mistralai/mistral-small-3.2-24b-instruct', 'model': 'mistralai/mistral-small-3.2-24b-instruct', 'min_support': 0.3}

multi-turn
  conversations=17 turns=36
  query accuracy=1.0000 mode accuracy=0.8889
  citation accuracy=0.6364 false refusal=0.0606
  abstention accuracy=1.0000
  referral target accuracy=0.0000 comparison accuracy=0.2500
  context contamination=0

errors: 0
```

## Local smoke

A local API run with `OWL_LESSON_MODE`, `OWL_PERSONA` and
`OWL_GROUNDING_VERIFY` on served the DADA lesson "What is a Boggart?" as one
buffered token after the check: 1,236 characters, 14 citations, no citation
errors, `scope=in_pack`, and a `lesson_verify` trace span of 7/7 factual
sentences supported with nothing dropped.

## Production smoke (2026-12-06)

After the merge and deploy of #374/#375, three DADA lesson requests against
https://api.monitus.org with `OWL_GROUNDING_VERIFY` on:

| Request | Wall time | Token events | Answer chars | Citations | Citation errors |
|---|---:|---:|---:|---:|---|
| What is a Boggart? | 11.15s | 1 | 1223 | 10 | none |
| What is the Disarming Charm? | 8.71s | 1 | 811 | 9 | none |
| How do you counter a boggart once you know its shape? | 9.69s | 1 | 1103 | 11 | none |

Median 9.69s. Each request buffered to one token and returned `scope=in_pack`
with a valid frame. The wall time includes generation and the claim check; the
claim judge alone measured 3.3-7.8s in the calibration above, so a single
request is noisy and the median is the recorded figure.

A production feedback request ("What is the Disarming Charm?", student answer
about Expelliarmus) returned 131 words, 4 book citations, no citation errors
and a provisional mark of 7/10 under the 180-word cap. A threaded lesson
request streamed 258 tokens, unchanged from the unvalidated route.

## Decision

Ship the validator on the stateless lesson route with the floor at 0.30 and
`OWL_GROUNDING_VERIFY` on by default. Superseded in part by #381: threaded
turns now validate with the unvalidated draft as context. Keep the binary gate and the claim
calibration; report the claim rate. Leave threaded follow-ups unvalidated and
record the comparison cascade as the remaining gap (#377). The next improvement
is a comparison-aware multi-turn validator.
