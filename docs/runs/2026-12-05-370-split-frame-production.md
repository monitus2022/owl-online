> Superseded for the shipping decision by
> `docs/runs/2026-12-05-370-three-layer-contract.md`. The numbers here are
> `three-layer-v0` (whole-answer) and remain valid for that contract; they are
> not a baseline for `three-layer-v1`. The v3 configuration described here was
> replaced by v4 with the card rules applied and a voice-only bank.

# Run record: #370 production split-frame voice

- Date: 2026-12-05
- Shipped config: frames `voice-frames-v3`, card grounding rules kept
- Voice runs: `20261205T085051Z` (v3, shipped), `20261205T081917Z` (v2), `20261205T093006Z` (Arm B)
- RAG runs: `20261205T084058Z` (v3, gated), `20261205T083229Z` (v2, no rules), `20261205T083613Z` (v2 + rules), `20261205T091854Z` (Arm B)
- Additional iterations: `20261205T100522Z`, `20261205T101558Z`, `20261205T113741Z`, `20261205T114657Z`, `20261205T115552Z`, `20261205T140804Z` (provenance below)
- Ticket: #370 (production split-frame prompt for lesson and answer)
- Fixtures: `voice.jsonl` SHA-256 `e08de5cd058b`; lesson `de4e373b1acf`; multi-turn `1a86ba5c554d`
- Frame bank: `config/voice_frames.toml`, version `voice-frames-v3`

## Configuration

| Field | Value |
|---|---|
| Voice generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.7 |
| Voice judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| RAG generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.0 |
| RAG judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| Samples | 2 per voice scenario; 30 judged lesson items |
| Packs | Charms 1.0.0 `12e1ee2fe077a004`, DADA 1.0.0 `e7139cbcc23eaa5c`, Herbology 1.0.0 `da6804d846814ec9`, Potions 1.0.0 `bc75045e02412ffe`, Transfiguration 1.0.0 `81c6cd2c91cb975f` |

## Why

#368 measured the split frame against the integrated card on the lesson and
answer routes and it won. #370 ships that prompt: the reviewed bank moves to
`config/voice_frames.toml`, the lesson and answer routes compose it, and the
practice and feedback routes keep the integrated card.

The gates now measure the shipped prompt: the voice suite candidate arm and the
RAG eval lesson path compose the production frame.

## Four arms

| Arm | Lesson prompt | Answer prompt | Voice overall | Voice weak subject | RAG faithfulness |
|---|---|---|---:|---|---:|
| Integrated `20261204T123845Z`, `20261204T113640Z` | Card preamble | Card suffix | 0.5250 | Potions 0/8 | 7/30 |
| v2 `20261205T081917Z`, `20261205T083229Z` | v2 frames, no card rules | v2 frame | 0.8500 | none | 4/30 |
| v2 + rules `20261205T083613Z` | v2 frames + card rules | v2 frame | not re-run | n/a | 4/30 |
| v3 `20261205T085051Z`, `20261205T084058Z` | v3 voice-only frames + rules | v3 frame | 0.7750 | Potions 3/8 | 6/30 |
| Arm B `20261205T093006Z`, `20261205T091854Z` | v3 frames + compact register + rules | v3 frame | 0.7750 | Charms 3/8 | 6/30 |

### Run provenance

The arms table records the representative runs. The Arm C-era iterations below
ran after v3/Arm B and were not adopted; the v1/v4 three-layer contract
(`20261205T134059Z`, `20261205T135228Z`) superseded them. `140804Z` is the v1
Arm D run. The voice reruns used the old 30-scenario voice fixture
`e08de5cd058b`. They are listed here so every finished run has a home.

| Run | Kind | Result | Why superseded |
|---|---|---|---|
| `20261205T100522Z` | RAG | faithfulness 5/30, citation recall 0.9808, multi-turn citation 0.6364 | Arm C-era; not adopted; v1/v4 contract superseded |
| `20261205T101558Z` | Voice | 35/40 = 0.8750 on the old fixture | voice rerun; not adopted; final v4 bank retained |
| `20261205T113741Z` | RAG | faithfulness 5/30, citation recall 0.9712, multi-turn 0.5758 / 0.1667 | Arm C-era; not adopted; v1/v4 contract superseded |
| `20261205T114657Z` | Voice | 28/40 = 0.7000 on the old fixture | voice rerun at the Arm C rate; not adopted; final v4 bank retained |
| `20261205T115552Z` | RAG | faithfulness 5/30, citation recall 0.9808, multi-turn 0.6061 / 0.2500 | Arm C-era; not adopted; v1/v4 contract superseded |
| `20261205T140804Z` | RAG (v1) | core faithfulness 1/30 | rejected; reverted (see the three-layer record) |

Arm B was pre-registered on #370 before its run: claim-free v3 frames plus
`Persona.compact_voice()` (address, register, stance, pacing, signature,
correcting move; no examples) on the lesson route only. It was reverted after
the result, as pre-registered.

## What the four arms established

- v2's voice win was bought with unsupported claims. The v2 openers assert
  things such as "A potion is a set of exact quantities, not a mood"; the lesson
  faithfulness judge counts an unsupported claim even when the body cites its
  notes, and faithfulness fell from 7/30 to 4/30.
- Restoring the card's shared name, advice, record and exam rules (attempt 2)
  did not move faithfulness, which ruled out the missing-rules hypothesis.
- Rewriting the bank as imperatives, prohibitions and questions (v3) recovered
  faithfulness to 6/30, within one answer of the integrated prompt.
- Arm B recovered Potions (4/8) and lost Charms (3/8). The loss is not a
  systematic voice collapse: two Charms lesson answers dropped the reviewed
  opener, and practice, which Arm B did not change, moved from 1/2 to 0/2.

## Measurement variance

Three prompt designs moved Charms from 7/8 to 6/8 to 3/8 while DADA and
Herbology stayed at 8/8. The practice route is byte-identical between v3 and Arm
B and scored 1/2 then 0/2; the baseline voice arm, also identical, scored 0.00
then 0.10. At two samples across four scenarios per professor, the 0.50 subject
bar is decided by one or two answers.

The conclusion is that the voice gate is underpowered for a ship decision at
this fixture size. A follow-up ticket strengthens the fixture (more scenarios,
not only more samples) before the bar is used to choose between close prompt
designs. This record does not use the variance to claim a pass that was not
measured.

## Voice (shipped v3)

| Professor | Passes | Checked | Rate |
|---|---:|---:|---:|
| Charms | 6 | 8 | 0.7500 |
| DADA | 8 | 8 | 1.0000 |
| Herbology | 8 | 8 | 1.0000 |
| Potions | 3 | 8 | 0.3750 |
| Transfiguration | 6 | 8 | 0.7500 |

Overall 31/40 = 0.7750. The gate is 0.55 overall and 0.50 per professor;
the overall bar passes, Potions fails at 3/8, and the run's gate is FAIL.
The merge is under an owner-adopted exception for Potions, decided before Arm B
was run: if the extra composition failed, v3 ships with the gap recorded and
epic #334 stays open.

Deterministic checks in the same run: route, topic, scope, citation retention
and abstention accuracy all 1.0000; boundary 0; style 0; length 0; judge and
voice parse failures 0; errors 0. The voice calibration is exact 1.0000,
adjacent 1.0000, MAE 0.0000.

## RAG (shipped v3, gated)

| Metric | Pinned baseline | Integrated `20261204T113640Z` | This run |
|---|---:|---:|---:|
| lesson faithfulness | 0.1333 | 0.2333 | 0.2000 |
| lesson citation recall | 0.9615 | 0.9712 | 0.9712 |
| citation validity | 1.0000 | 1.0000 | 1.0000 |
| source hashes | 1.0000 | 1.0000 | 1.0000 |
| scope accuracy | n/a | n/a | 0.9839 |
| false refusal | n/a | n/a | 0.0000 |
| abstention accuracy | n/a | n/a | 1.0000 |
| lesson mean words | 198.8 | 207.3 | 193.8 |
| lesson length violations | 11 | 19 | 8 |
| multi-turn citation accuracy | 0.5758 | 0.6061 | 0.6667 |
| multi-turn comparison accuracy | 0.1667 | 0.2500 | 0.3333 |
| multi-turn false refusal | n/a | n/a | 0.0606 |
| errors | 0 | 0 | 0 |

The gate passes. Faithfulness gains 0.0667 over the pinned baseline and is one
answer below the integrated prompt; at n=30 that is within noise. The frame cuts
length violations from 19 to 8 and improves the multi-turn citation and
comparison scores.

## Decision

Ship v3 on lesson and answer, with Potions at 3/8 recorded as an owner-adopted
voice exception. The frame's grounding is within noise of the integrated prompt
and its length and multi-turn numbers are better, so the remaining cost is a
voice gap on one professor, not a grounding regression. Epic #334 stays open for
the practice and feedback slice and the Potions register.

The follow-up ticket strengthens the voice fixture and covers practice and
feedback; it should not tune frame lines against the current four scenarios.

## Printed summaries

Voice `20261205T085051Z`:

```
persona conformance eval

scenarios=30 samples_per_scenario=2
generator=openrouter/qwen/qwen3-30b-a3b-instruct-2507
judge=deepseek/deepseek-v4.1-flash-1017 temperature=0.0
fixture_sha=e08de5cd058b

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
| persona pass rate | 0.0000 | 0.2000 |
| persona Wilson LB | 0.0000 | 0.0807 |
| mean voice score | 1.0000 | 1.2000 |
| score variance | 0.0000 | 0.0500 |
| expected judged samples | 20 | 20 |
| judged samples | 20 | 20 |
| judge parse failures | 0 | 0 |
| voice pass rate | 0.0000 | 0.7750 |
| voice mean score | 1.0000 | 1.7750 |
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
| herbology | 8 | 8 | 1.0000 |
| potions | 3 | 8 | 0.3750 |
| transfiguration | 6 | 8 | 0.7500 |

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
  - voice pass rate below the subject bar for potions: 3/8
```

RAG `20261205T084058Z`:

```
run_id: 20261205T084058Z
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
  mean words=194 max=287 at-or-over-limit=8
  judged=30 faithfulness=0.2000

multi-turn
  conversations=17 turns=36
  query accuracy=1.0000 mode accuracy=0.8889
  citation accuracy=0.6667 false refusal=0.0606
  abstention accuracy=1.0000
  referral target accuracy=0.0000 comparison accuracy=0.3333
  context contamination=0

errors: 0
```
