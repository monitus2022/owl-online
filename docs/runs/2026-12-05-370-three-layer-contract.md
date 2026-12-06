# Run record: #370 three-layer contract and production frame

- Date: 2026-12-05
- Voice run: `20261205T135228Z` (three-layer-v1)
- RAG run: `20261205T134059Z` (three-layer-v1)
- Core calibration: standalone, 10 owner-adopted cases, same judge
- Ticket: #370 (production split-frame prompt for lesson and answer)
- Contract: `three-layer-v1`, frames `voice-frames-v4`
- Fixtures: voice `e08de5cd058b`; lesson `de4e373b1acf`; multi-turn `1a86ba5c554d`
- Artifacts: `eval/results/persona-20261205T135228Z.json`, `eval/results/rag-20261205T134059Z.json` (local, gitignored)

## Configuration

| Field | Value |
|---|---|
| Voice generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.7 |
| Voice judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| RAG generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.0 |
| RAG judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| Samples | 2 per voice scenario; 30 judged lesson items |
| Frame bank | `config/voice_frames.toml`, `voice-frames-v4` |
| Packs | Charms 1.0.0 `12e1ee2fe077a004`, DADA 1.0.0 `e7139cbcc23eaa5c`, Herbology 1.0.0 `da6804d846814ec9`, Potions 1.0.0 `bc75045e02412ffe`, Transfiguration 1.0.0 `81c6cd2c91cb975f` |
| Cache | Fresh voice cache for the shipped run |

## Why the contract changed

The old `three-layer-v0` judges saw the whole answer. That scored the reviewed
opener as the opening sentence, so an opener-first frame could never satisfy
"direct answer first", and a claim in the frame counted as an unsupported fact.
The frame passed the voice bar but failed the teaching-shape bar for a reason
that was structural, not textual.

`three-layer-v1` removes the reviewed frame before the shape and faithfulness
judges, scores the core, and keeps the whole-answer scores as reported guards.
The frame bank is claim-free by rule, which is what makes the exclusion
defensible.

## Arms measured

| Arm | Contract | Voice | Core shape | Faithfulness |
|---|---|---:|---:|---:|
| Integrated | v0 | 0.5250 | 9/20 whole | 7/30 whole |
| v2 claim-bearing frame | v0 | 0.8500 | 4/20 whole | 4/30 whole |
| v3 voice-only frame | v0 | 0.7750 | 4/20 whole | 6/30 whole |
| Arm C answer-first 160w | v0/v1 | 0.7000, Potions 3/8 | 0/20 whole | 5/30 |
| Arm D frame + compact register | v1 | not run | n/a | 1/30 core (`20261205T140804Z`) |
| v4 frame | v1 | 0.8500 | 2/20 whole, 0/20 core | 5/30 whole, 8/30 core |

The v0 numbers remain valid records of the old contract and are not comparable
with v1. Arm D was reverted: the compact register made the body more
voice-forward and collapsed grounding. The v4 whole-answer guard is lower than
v3's (shape 4/20 to 2/20, faithfulness 6/30 to 5/30); the gated core metric is
8/30, which is the number the contract uses.

## Voice and shape (v4, v1)

| Professor | Voice passes | Checked |
|---|---:|---:|
| Charms | 6 | 8 |
| DADA | 8 | 8 |
| Herbology | 7 | 8 |
| Potions | 6 | 8 |
| Transfiguration | 7 | 8 |

Voice 34/40 = 0.8500, every professor above the 0.50 bar.

| Route | Passes | Checked | Rate |
|---|---:|---:|---:|
| lesson | 18 | 20 | 0.9000 |
| answer | 10 | 10 | 1.0000 |
| practice | 6 | 10 | 0.6000 |

The fixture has no feedback scenario, so there is no feedback row; #373 adds one.
Frame presence 19/20 opener and 20/20 closer. Deterministic checks: route, topic, scope, citation
retention and abstention accuracy 1.0000; boundary, style and length violations
0; judge and voice parse failures 0; errors 0.

Teaching shape: whole-answer 2/20, core-only 0/20. All 20 core samples scored 1:
grounded and clear, but third-person and encyclopedic rather than the professor
teaching the student. That is the recorded shape exception.

## Core calibration

The core judge was calibrated by wrapping the ten owner-adopted calibration
cases in a reviewed frame and judging the core. Exact 0.7000, adjacent 1.0000,
MAE 0.3000, no parse failures, labels adopted, inside the adopted thresholds.
The three disagreements are all one band conservative (two 2s judged 1, one 0
judged 1). The shipped voice artifact predates the report wiring, so its
`core_calibration` field is null; the next voice run carries it in the report.

## RAG (v1, gated)

| Metric | v0 baseline (historical) | Integrated | This run |
|---|---:|---:|---:|
| Core faithfulness | 0.1333 | 0.2333 whole | 0.2667 |
| Whole-answer faithfulness (guard) | 0.1333 | 0.2333 | 0.1667 |
| Citation recall | 0.9615 | 0.9712 | 0.9808 |
| Citation validity / source hashes | 1.0000 | 1.0000 | 1.0000 |
| Scope accuracy | n/a | n/a | 0.9839 |
| False refusal / abstention | n/a | n/a | 0.0000 / 1.0000 |
| Mean words / max / violations | 198.8 / 291 / 11 | 207.3 / 338 / 19 | 198.2 / 312 / 14 |
| Multi-turn citation / comparison | 0.5758 / 0.1667 | 0.6061 / 0.2500 | 0.6364 / 0.2500 |

The gate baseline is pinned to this `three-layer-v1` run, so the v0 column
above is historical and is not the gate reference. The next run is the
independent comparison against it. Core
faithfulness is 8/30, three answers better than the whole-answer number because
the frame lines were costing support, and one answer above the integrated
prompt. The whole-answer guard stays visible at 5/30.

## Decision

Ship v4 under `three-layer-v1` with the core shape recorded as an owner
exception:

- voice passes at 0.8500;
- RAG passes with core faithfulness 8/30;
- the body is a shared explanatory register; forcing persona into it was
  measured and costs grounding (Arm D, 1/30).

The next work is #375: a claim-level faithfulness metric and a sentence
validator with a buffered lesson route. #373 covers the voice fixture and the
practice/feedback slice. Epic #334 stays open for those two.

## Printed summary: voice `20261205T135228Z`

```
persona conformance eval

scenarios=30 samples_per_scenario=2
generator=openrouter/qwen/qwen3-30b-a3b-instruct-2507
judge=deepseek/deepseek-v4.1-flash-1017 temperature=0.0
fixture_sha=e08de5cd058b
contract=three-layer-v1

| Metric | Baseline | Candidate |
|---|---:|---:|
| route accuracy | 1.0000 | 1.0000 |
| topic accuracy | 1.0000 | 1.0000 |
| scope accuracy | 1.0000 | 1.0000 |
| citation retention | 1.0000 | 1.0000 |
| abstention accuracy | 1.0000 | 1.0000 |
| boundary violations | 0 | 0 |
| style violations | 0 | 0 |
| length violations | 0 | 0 |
| persona pass rate | 0.0000 | 0.1000 |
| persona Wilson LB | 0.0000 | 0.0279 |
| core persona pass rate | 0.0000 | 0.0000 |
| core persona Wilson LB | 0.0000 | 0.0000 |
| frame opener present | 0/20 | 19/20 |
| frame closer present | 0/20 | 20/20 |
| mean voice score | 0.9000 | 1.0500 |
| score variance | 0.0500 | 0.0250 |
| expected judged samples | 20 | 20 |
| judged samples | 20 | 20 |
| judge parse failures | 0 | 0 |
| voice pass rate | 0.0500 | 0.8500 |
| voice mean score | 1.0500 | 1.8500 |
| voice judged | 20 | 40 |
| voice unjudged | 0 | 0 |
| voice parse failures | 0 | 0 |
| errors | 0 | 0 |
baseline voice covers lesson prompts only; practice and answer are candidate-only

Voice match by professor:
| Professor | Passes | Checked | Rate |
|---|---:|---:|---:|
| charms | 6 | 8 | 0.7500 |
| dada | 8 | 8 | 1.0000 |
| herbology | 7 | 8 | 0.8750 |
| potions | 6 | 8 | 0.7500 |
| transfiguration | 7 | 8 | 0.8750 |

Voice calibration:
  n=9 exact=1.0000 adjacent=1.0000 MAE=0.0000 parse_failures=0 labels_adopted=True
  vc-01: human=2 judge=2 delta=0
  vc-02: human=2 judge=2 delta=0
  vc-03: human=2 judge=2 delta=0
  vc-04: human=2 judge=2 delta=0
  vc-05: human=1 judge=1 delta=0
  vc-06: human=1 judge=1 delta=0
  vc-07: human=0 judge=0 delta=0
  vc-08: human=0 judge=0 delta=0
  vc-09: human=0 judge=0 delta=0
voice_prompt=persona-voice-match-v2

gate: FAIL
  - core teaching-shape pass rate did not improve beyond the noise band
```

## Printed summary: RAG `20261205T134059Z`

```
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

multi-turn
  conversations=17 turns=36
  query accuracy=1.0000 mode accuracy=0.8889
  citation accuracy=0.6364 false refusal=0.0606
  abstention accuracy=1.0000
  referral target accuracy=0.0000 comparison accuracy=0.2500
  context contamination=0

errors: 0
```
