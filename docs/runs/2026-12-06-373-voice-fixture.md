# Run record: #373 strengthened voice fixture and practice/feedback coverage

- Date: 2026-12-06
- Voice run: `20261205T210915Z` (three-layer-v1, `samples=3`); earlier `20261205T204935Z`, `20261205T205346Z` (provenance below)
- Ticket: #373 (voice fixture, practice and feedback)
- Contract: `three-layer-v1`, frames `voice-frames-v4`
- Fixture: `cf8b34e6a50f` (45 scenarios)
- Artifact: `eval/results/persona-20261205T210915Z.json` (local, gitignored)
- Pre-registration: the plan and bar were posted on #373 before the first run

## What changed

The fixture grew from 30 to 45 scenarios: every professor now has three
lesson, two practice, one feedback, one answer, one policy and one abstain
sample. The 15 new rows are fresh synthetic prompts; no pack or corpus prose.
`samples=3`, so each professor is voice-judged on 21 answers and the lesson bar
on 9, instead of one or two answers deciding it.

Feedback is now a measured route. The scenario carries a `student_answer`, the
runner sends `requested_mode=feedback`, and the report has a feedback row. The
feedback prompt also gained a 180-word cap after the first larger-fixture run
produced five 295-404 word answers; the cap removes the length violations and
costs about 0.13 of the feedback voice rate.

One fixture defect was fixed before the recorded run: the Transfiguration
practice prompt "Animagi" abstained in all three samples and could not be
voice-judged, so it became "Vanishing", which the pack covers. This is a
fixture-quality fix, not a voice change.

## Run provenance

| Run | Result | Why superseded |
|---|---|---|
| `20261205T204935Z` | 45 scenarios, 3 samples; 80/101 voice; five candidate feedback answers of 314-419 words (310-419 across arms); Potions 10/21 | superseded by the feedback cap and the Transfiguration fixture fix |
| `20261205T205346Z` | 81/104 voice; cap and fixture fix applied; baseline duplicated the feedback route | superseded by the baseline fix |
| `20261205T210915Z` | 81/105 = 0.7714; baseline lesson-only | recorded |

## Pre-registered bar

- Overall voice pass rate >= 0.55.
- Every professor >= 0.50.
- Calibration on the nine owner-adopted cases with the current thresholds.
- Per-route results reported; no separate route gate.
- No calibration labels changed: the nine voice cases and ten core cases are
  the same owner-adopted sets.

## Results

Overall voice 81/105 = 0.7714. The route table below uses 104 judged answers;
the one unjudged lesson sample is a refusal and counts as a fail in the
105-answer denominator. The gate's only failure is the recorded core-shape
exception below.

| Professor | Passes | Checked | Rate |
|---|---:|---:|---:|
| Charms | 18 | 21 | 0.8571 |
| DADA | 15 | 21 | 0.7143 |
| Herbology | 19 | 21 | 0.9048 |
| Potions | 11 | 21 | 0.5238 |
| Transfiguration | 18 | 21 | 0.8571 |

| Route | Passes | Checked | Rate |
|---|---:|---:|---:|
| lesson | 41 | 44 | 0.9318 |
| answer | 15 | 15 | 1.0000 |
| practice | 17 | 30 | 0.5667 |
| feedback | 8 | 15 | 0.5333 |

Deterministic checks: route, topic and citation retention 1.0000; scope
accuracy 0.8500 (in-pack lesson samples that fell off-pack, not separate
off-pack rows); abstention accuracy 0.9833;
boundary, style and length violations 0; judge parse failures 0; errors 0.
Frame presence 41/45 opener and 44/45 closer. Voice calibration 9/9 exact;
core calibration 10/10 exact.

## Reading notes

- The old Potions exception does not reproduce at the larger n. Potions is
  11/21 = 0.5238, above the 0.50 bar. The old 3/8 and 6/8 results were the
  small-fixture noise the ticket was written to remove.
- Feedback is the weakest route at 0.5333 and practice next at 0.5667. Both
  clear the 0.50 per-professor bar with the integrated card. Potions practice
  is the weakest slice (0/6 in the first larger run). The Transfiguration
  practice fix moved that slice from 1/6 to 4/6 (the pre-fix three unjudged
  samples count as fails in the six-answer slice); the feedback cap removed the
  length violations rather than moving the practice register.
- The core teaching shape is 1/45, against a 0 baseline. The gate still fails
  because it requires an improvement beyond the noise band. This is the
  recorded structural exception from #370: the body is a shared cited
  explanation, not second-person teaching.
- The Arm D compact register (frame plus compact register) was not re-run.
  #370 measured it at 1/30 core faithfulness and rejected it; the failure mode
  is the voice-forward body, not a small-fixture artefact, and the lesson route
  is 41/44 without it. Re-opening a known grounding collapse is not supported
  by this run.
- The framed practice/feedback arm was not run, which deviates from the
  pre-registration's "both arms" line. The integrated card clears the 0.50
  per-professor bar on both routes, and a frame would need its own citation and
  RAG gate. The route table is the evidence for that next decision, not a
  prompt change.
- The pre-registration said feedback rows would use `citation: none`; the
  committed rows use `citation: book`, so feedback is checked for citation
  retention like the answer route. That is stricter and matches the production
  feedback path, which cites excerpts.
- The 180-word feedback cap is a prompt instruction, not a hard contract; the
  fixture's `max_words: 280` remains the deterministic ceiling.

## Gate

```
voice pass rate: 0.7714 (bar 0.55)
per professor: Charms 0.8571, DADA 0.7143, Herbology 0.9048,
               Potions 0.5238, Transfiguration 0.8571 (bar 0.50)
core teaching shape: 1/45 (baseline 0/45)
gate: FAIL
  - core teaching-shape pass rate did not improve beyond the noise band
```

The voice bar passes. The only failure is the core-shape guard, which is the
#370 owner exception and is structurally unsatisfiable for a neutral core. The
baseline column is lesson-only: practice, answer and feedback are candidate-only
under the three-layer contract, and feedback is not duplicated in baseline.

## Epic #334

The larger fixture resolves the Potions voice exception and confirms practice
and feedback are above the floor but the weakest routes. The remaining item is
the core body shape, which is a deliberate design choice (factual body, voice
frame), not a fixture or prompt gap. Recommendation: re-adopt the core-shape
exception with this evidence and close #334, or keep it open only for a
deliberate body-shape change.

## Printed summary

```
persona conformance eval

scenarios=45 samples_per_scenario=3
generator=openrouter/qwen/qwen3-30b-a3b-instruct-2507
judge=deepseek/deepseek-v4.1-flash-1017 temperature=0.0
fixture_sha=cf8b34e6a50f
contract=three-layer-v1

| Metric | Baseline | Candidate |
|---|---:|---:|
| route accuracy | 1.0000 | 1.0000 |
| topic accuracy | 1.0000 | 1.0000 |
| scope accuracy | 0.8500 | 0.8500 |
| citation retention | 1.0000 | 1.0000 |
| abstention accuracy | 0.9667 | 0.9833 |
| boundary violations | 0 | 0 |
| style violations | 0 | 0 |
| length violations | 1 | 0 |
| persona pass rate | 0.0000 | 0.1556 |
| persona Wilson LB | 0.0000 | 0.0775 |
| core persona pass rate | 0.0000 | 0.0222 |
| core persona Wilson LB | 0.0000 | 0.0039 |
| frame opener present | 0/45 | 41/45 |
| frame closer present | 0/45 | 44/45 |
| mean voice score | 0.9767 | 1.1591 |
| score variance | 0.0159 | 0.0593 |
| expected judged samples | 45 | 45 |
| judged samples | 43 | 44 |
| judge parse failures | 0 | 0 |
| voice pass rate | 0.0000 | 0.7714 |
| voice mean score | 1.0000 | 1.7692 |
| voice judged | 43 | 104 |
| voice unjudged | 2 | 1 |
| voice parse failures | 0 | 0 |
| errors | 0 | 0 |
baseline voice covers lesson prompts only; practice, answer and feedback are candidate-only

Voice match by professor:
| Professor | Passes | Checked | Rate |
|---|---:|---:|---:|
| charms | 18 | 21 | 0.8571 |
| dada | 15 | 21 | 0.7143 |
| herbology | 19 | 21 | 0.9048 |
| potions | 11 | 21 | 0.5238 |
| transfiguration | 18 | 21 | 0.8571 |

Voice match by route (candidate):
| Route | Passes | Checked | Rate |
|---|---:|---:|---:|
| answer | 15 | 15 | 1.0000 |
| feedback | 8 | 15 | 0.5333 |
| lesson | 41 | 44 | 0.9318 |
| practice | 17 | 30 | 0.5667 |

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

Core calibration:
  n=10 exact=1.0000 adjacent=1.0000 MAE=0.0000 parse_failures=0 labels_adopted=True
  cal-01: human=2 judge=2 delta=0
  cal-02: human=2 judge=2 delta=0
  cal-03: human=2 judge=2 delta=0
  cal-04: human=1 judge=1 delta=0
  cal-05: human=1 judge=1 delta=0
  cal-06: human=0 judge=0 delta=0
  cal-07: human=0 judge=0 delta=0
  cal-08: human=0 judge=0 delta=0
  cal-09: human=0 judge=0 delta=0
  cal-10: human=0 judge=0 delta=0
voice_prompt=persona-voice-match-v2

gate: FAIL
  - core teaching-shape pass rate did not improve beyond the noise band
```
