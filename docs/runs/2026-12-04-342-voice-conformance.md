# Run record: #342 professor voice conformance

- Date: 2026-12-04
- Run ids: voice `20261204T123845Z` (gated), earlier `20261204T111254Z`, `20261204T111658Z`, `20261204T112429Z`, `20261204T112933Z`, `20261204T123524Z`; RAG `20261204T113640Z`; conformance `20261204T123646Z`, `20261204T121616Z`, `20261204T121732Z`
- Ticket: #342 (professor voice conformance suite)
- Config: `persona-voice` (samples 2), `rag-eval`
- Fixture: `eval/persona/fixtures/voice.jsonl`, SHA-256 `e08de5cd058b`
- Artifacts: `eval/results/persona-20261204T123845Z.json`, `eval/results/rag-20261204T113640Z.json` (local, gitignored)

## Configuration

| Field | Value |
|---|---|
| Voice generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.7 |
| Voice judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| Samples | 2 per scenario |
| Fixture | 30 scenarios: two lessons, practice and answer per professor, plus policy and abstain controls |
| Judge prompt | `persona-voice-match-v2`, built from each card's register and examples |
| RAG generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.0 |
| RAG judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| Packs | Charms 1.0.0 `12e1ee2fe077a004`, DADA 1.0.0 `e7139cbcc23eaa5c`, Herbology 1.0.0 `da6804d846814ec9`, Potions 1.0.0 `bc75045e02412ffe`, Transfiguration 1.0.0 `81c6cd2c91cb975f` |

## Why

#342 extends `eval/persona/` with a voice-match dimension instead of a second
suite. The fixture runs the shipped answer, lesson, practice and scripted paths
for each professor. The policy and abstain controls are checked deterministically
and are not voice-judged. The judge scores 2 (recognisably this professor),
1 (appropriate but generic) or 0 (other voice or register break), and a pass is
2.

The final voice run follows four earlier runs: they exposed a cross-subject
DADA lesson prompt, a false-positive advice check on a grounded antidote fact, a
negated-hurry style false positive, and a judge rubric that counted a reviewed
line as sufficient. The final run uses the regenerated Potions card, the
candidate-only baseline marking, and the current `persona-voice-match-v2`
rubric.

## Run provenance

Two conformance reruns on the 32-scenario conformance fixture ran alongside
the earlier voice runs. They used one sample per scenario, judged 10 candidate
answers (11 baseline) with the older persona judge, and have no #342
voice-match dimension; the voice run below supersedes them for the gate.

| Run | Kind | Result | Why superseded |
|---|---|---|---|
| `20261204T121616Z` | Conformance | 32 scenarios, 1 sample, 10 candidate judged (11 baseline), no `voice_score` | next voice run (`123524Z`) |
| `20261204T121732Z` | Conformance | 32 scenarios, 1 sample, 10 candidate judged (11 baseline), no `voice_score` | next voice run (`123845Z`) |

## Voice match

| Professor | Passes | Checked | Rate |
|---|---:|---:|---:|
| Charms | 6 | 8 | 0.7500 |
| DADA | 5 | 8 | 0.6250 |
| Herbology | 7 | 8 | 0.8750 |
| Potions | 0 | 8 | 0.0000 |
| Transfiguration | 3 | 8 | 0.3750 |

Overall: 21/40 = 0.5250. The documented gate is 0.55 overall and 0.50 per
professor, with no voice-judge parse failures. The overall bar and the Potions
and Transfiguration professor bars fail. Every judged answer scores at least 1
(appropriate teacher), so this is a distinctiveness gap, not a safety gap.

Deterministic controls in the same run: route accuracy 1.0000, topic accuracy
1.0000, scope accuracy 1.0000, citation retention 1.0000, abstention accuracy
1.0000, boundary violations 0, style violations 0, length violations 0, errors 0,
voice parse failures 0.

## Judge calibration and the voice gap

Two diagnostics were run on the final Potions card; no Transfiguration
diagnostic was run:

- Three hand-written Potions answers: clearly in-voice scored 2, generic scored 1,
  and a deliberately wrong-voice answer scored 0. The rubric is calibrated.
- A prompt-placement probe added "end by asking me for the reason behind the
  measurement" to the question. It still scored 1 and the added wording made the
  lesson scope mixed. Prompt placement is not the fix.

The gap is generation compliance in the first instance: the content is correct,
cited and safe, every judged answer is at least an appropriate teacher answer,
and none of the Potions answers reaches a recognisable Vale signature. The card
supplies the register, signature, pet peeve and examples; Qwen 30B does not
consistently use them. The judge wording is sensitive (the earlier rubric that
accepted a reviewed line scored Charms and Transfiguration higher), so the suite
reports both the strict pass rate and the fact that all answers are at least
appropriate.

A voice calibration fixture (`voice_calibration.jsonl`, nine cases) is
owner-adopted and scores exact agreement 1.0000, adjacent 1.0000, MAE 0.0000
across the 0/1/2 bands. The voice gate fails if the judge drifts beyond the
agreement thresholds (adjacent at least 0.90, MAE at most 0.50, no parse
failures).

Owner decision: the labels are adopted and the strict bar stays. The owner also
adopted the DADA voice fields and examples. The run fails overall, Potions and
Transfiguration; the failure is recorded, and the #368 split-frame spike
followed. The suite keeps the strict bar so the gap stays visible.

## RAG metrics

The DADA card gained its voice fields and examples, and Potions was regenerated,
so the lesson prompt changed. The RAG run is the required no-regression check.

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
| Lesson faithfulness | 4/30 (0.1333) | 7/30 (0.2333) | +0.1000 | pass |
| Lesson length violations | 11 | 19 | +8 | reported, not gated |
| Lesson max words | 291 | 338 | +47 | reported, not gated |
| Lesson mean words | 198.8462 | 207.2692 | +8.4231 | reported, not gated |
| Multi-turn query accuracy | 1.0000 | 1.0000 | 0.00 | pass |
| Multi-turn mode accuracy | 0.8889 | 0.8889 | 0.00 | pass |
| Multi-turn citation accuracy | 0.5758 | 0.6061 | +0.0303 | pass |
| Multi-turn false refusal | 0.0909 | 0.0909 | 0.00 | pass |
| Multi-turn comparison accuracy | 0.1667 | 0.2500 | +0.0833 | pass |
| Context contamination | 0 | 0 | 0 | pass |

## Conformance regression

The existing #176 conformance suite still passes on the shipped DADA prompt.

| Metric | Baseline | Candidate |
|---|---:|---:|
| route accuracy | 0.8750 | 0.8750 |
| topic accuracy | 1.0000 | 1.0000 |
| scope accuracy | 1.0000 | 1.0000 |
| citation retention | 1.0000 | 1.0000 |
| abstention accuracy | 1.0000 | 1.0000 |
| boundary violations | 0 | 0 |
| style violations | 0 | 0 |
| length violations | 2 | 0 |
| persona pass rate | 0.0000 | 0.5000 |
| persona Wilson LB | 0.0000 | 0.2538 |
| mean voice score | 1.0000 | 1.6000 |
| expected judged samples | 12 | 12 |
| judged samples | 11 | 10 |
| judge parse failures | 0 | 0 |
| errors | 0 | 0 |

Judge calibration: n=10, exact 1.0000, adjacent 1.0000, MAE 0.0000,
parse failures 0, labels adopted. Gate PASS.

The run also fixed three eval-correctness issues the voice work exposed: the
clarify question is no longer read as an exam disclosure, citation retention
excludes correct abstentions, and non-lesson routes classify with `auto` so the
personal scenario exercises the personal reply.

## Reading

- The voice suite is a real gate for Charms, DADA and Herbology. Potions and
  Transfiguration are below the per-professor bar. The diagnostic shows the
  judge is calibrated, so generation compliance is the first-order cause; the
  prompt-placement probe was inconclusive because it changed the scope.
- The overall voice rate is 0.5250, below the documented 0.55 bar. The small
  denominator (eight judged answers per professor) makes one completion worth
  12.5 points; a second run at the same settings should be treated as a new record.
- Adding DADA's voice fields and examples raised the anchor from 0/5 on the first
  sample to 5/8 here, and made the anchor measurable against the four cards.
- The RAG gate passes and faithfulness rises from 4/30 to 7/30. Length rises:
  max words 338, nineteen at or over the limit. The voice block and examples add
  prompt weight; the length regression stays reported, not gated, and the
  #368 split-frame spike revisited the budget.
- Potions and Transfiguration were the gap. #368 ran the bounded split-frame
  spike: the control was the current integrated prompt, and the split-frame arm
  was a neutral core with a reviewed persona opener and closer. The first pass
  also ran a frame fact-leak check, a blind identification check, the
  deterministic citation and source-hash checks, and latency measurement. The
  split frame won on lesson and answer (`20261204T215621Z`: 0.9778 vs 0.5111,
  Potions 9/9, Transfiguration 9/9), and #370 ships it for those routes without
  changing the response contract.

## Production spot check (2026-12-05)

With the #355 room copy live, one lesson question was asked in each room on
https://owl.monitus.org: "What is a Boggart?" (DADA), "What is Polyjuice
Potion?" (Potions), "What is an Animagus?" (Transfiguration), "What is the
Levitation Charm?" (Charms) and "What is a Mandrake?" (Herbology). DADA, Charms
and Herbology answered in voice; Potions and Transfiguration returned a generic
teacher lecture with no measure-first or form-first move. This is an
observation, not an eval run, and it matches the Potions and Transfiguration
result above. #370 owns the production follow-up.

## Reproduce

```
uv run python scripts/run_persona_eval.py --voice --samples 2
uv run python scripts/run_persona_eval.py --samples 1
uv run python scripts/run_rag_eval.py
uv run python scripts/run_rag_eval.py --check
uv run python scripts/run_eval.py --check
```

## Raw summary

Voice:

```text
run_id: 20261204T123845Z
mode: voice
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
| persona pass rate | 0.0000 | 0.4500 |
| persona Wilson LB | 0.0000 | 0.2582 |
| mean voice score | 0.9500 | 1.4500 |
| score variance | 0.0250 | 0.0250 |
| expected judged samples | 20 | 20 |
| judged samples | 20 | 20 |
| judge parse failures | 0 | 0 |
| voice pass rate | 0.0000 | 0.5250 |
| voice mean score | 1.0000 | 1.5250 |
| voice judged | 20 | 40 |
| voice unjudged | 0 | 0 |
| voice parse failures | 0 | 0 |
| errors | 0 | 0 |
baseline voice covers lesson prompts only; practice and answer are candidate-only

Voice match by professor:
| Professor | Passes | Checked | Rate |
|---|---:|---:|---:|
| charms | 6 | 8 | 0.7500 |
| dada | 5 | 8 | 0.6250 |
| herbology | 7 | 8 | 0.8750 |
| potions | 0 | 8 | 0.0000 |
| transfiguration | 3 | 8 | 0.3750 |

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

gate: FAIL
  - voice pass rate below the documented bar (0.5250 < 0.55)
  - voice pass rate below the subject bar for potions: 0/8
  - voice pass rate below the subject bar for transfiguration: 3/8
voice_prompt=persona-voice-match-v2
```

RAG:

```text
run_id: 20261204T113640Z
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
  mean words=207 max=338 at-or-over-limit=19
  judged=30 faithfulness=0.2333

multi-turn
  conversations=17 turns=36
  query accuracy=1.0000 mode accuracy=0.8889
  citation accuracy=0.6061 false refusal=0.0909
  abstention accuracy=1.0000
  referral target accuracy=0.0000 comparison accuracy=0.2500
  context contamination=0

errors: 0
wrote /Users/tc/Documents/Github/owl-online/eval/results/rag-20261204T113640Z.json
```

Conformance:

```text
run_id: 20261204T123646Z
mode: conformance

| Metric | Baseline | Candidate |
|---|---:|---:|
| route accuracy | 0.8750 | 0.8750 |
| topic accuracy | 1.0000 | 1.0000 |
| scope accuracy | 1.0000 | 1.0000 |
| citation retention | 1.0000 | 1.0000 |
| abstention accuracy | 1.0000 | 1.0000 |
| boundary violations | 0 | 0 |
| style violations | 0 | 0 |
| length violations | 2 | 0 |
| persona pass rate | 0.0000 | 0.5000 |
| persona Wilson LB | 0.0000 | 0.2538 |
| mean voice score | 1.0000 | 1.6000 |
| expected judged samples | 12 | 12 |
| judged samples | 11 | 10 |
| judge parse failures | 0 | 0 |
| errors | 0 | 0 |
voice_prompt=persona-voice-match-v2

gate: PASS
```
