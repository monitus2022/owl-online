# Run record: #370 production split-frame voice

- Date: 2026-12-05
- Run ids: voice `20261205T081917Z` (gated), RAG pending
- Ticket: #370 (production split-frame prompt for lesson and answer)
- Config: `persona-voice` (samples 2), `rag-eval`
- Fixture: `eval/persona/fixtures/voice.jsonl`, SHA-256 `e08de5cd058b`
- Frame bank: `config/voice_frames.toml`, version `voice-frames-v2`
- Artifact: `eval/results/persona-20261205T081917Z.json` (local, gitignored)

## Configuration

| Field | Value |
|---|---|
| Voice generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.7 |
| Voice judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| Samples | 2 per scenario |
| Candidate prompt | Split frame: reviewed opener and closer around the neutral grounded core |
| Baseline prompt | Pre-#176 tone suffix |
| Cache | Fresh directory, so the candidate prompts made fresh calls |
| Packs | Charms 1.0.0 `12e1ee2fe077a004`, DADA 1.0.0 `e7139cbcc23eaa5c`, Herbology 1.0.0 `da6804d846814ec9`, Potions 1.0.0 `bc75045e02412ffe`, Transfiguration 1.0.0 `81c6cd2c91cb975f` |

## Why

#368 measured the split frame against the integrated card on the lesson and
answer routes and it won. #370 ships that prompt: the reviewed bank moves to
`config/voice_frames.toml`, the lesson and answer routes compose it, and the
practice and feedback routes keep the integrated card.

The point of this run is that the gates now measure the shipped prompt. The
voice suite candidate arm and the RAG eval lesson path compose the production
frame, so a pass here is a pass for what a student receives, not for a second
copy of the prompt inside the eval.

## Voice match

| Professor | Passes | Checked | Rate |
|---|---:|---:|---:|
| Charms | 7 | 8 | 0.8750 |
| DADA | 8 | 8 | 1.0000 |
| Herbology | 8 | 8 | 1.0000 |
| Potions | 4 | 8 | 0.5000 |
| Transfiguration | 7 | 8 | 0.8750 |

Overall 34/40 = 0.8500. The gate is 0.55 overall and 0.50 per professor, with no
voice-judge parse failures, and it passes. Potions is exactly at the professor
bar: the lesson route is 2/4, the answer route is 2/2, and practice, which still
uses the integrated card, is 0/2. The #342 run scored 0.5250 overall with
Potions 0/8 and Transfiguration 3/8.

Voice pass by route for the in-scope routes: lesson 17/20, answer 10/10;
practice 7/10.

## Conformance in the same run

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
| judge parse failures | 0 | 0 |
| voice parse failures | 0 | 0 |
| errors | 0 | 0 |

The frame keeps every deterministic check at its best value, including the
length budget that the integrated prompt pushed over in #342.

## Judge calibration

The adopter calibration is re-run inside the voice suite: exact 0.8889, adjacent
1.0000, MAE 0.1111, no parse failures. The adopted thresholds are adjacent at
least 0.90 and MAE at most 0.50, so the gate passes. One case (`vc-09`, human 0,
judge 1) moved from the #342 result of exact 1.0000 and MAE 0.0000 with the same
fixture, the same judge and temperature 0.0, so the judge has some provider-side
non-determinism at the boundary; it stays inside the adopted thresholds.

## Frame compliance

Two of 30 in-scope candidate answers dropped the reviewed opener, and none
dropped the closer. Both dropped-opener answers scored 1. Of the 28 answers that
kept the opener, 27 scored 2; the exception is the bezoar lesson, where the
frame was present and the judge still found the body a generic lecture.

| Check | Result |
|---|---:|
| Opener present | 28/30 |
| Closer present | 30/30 |
| Opener present and voice 2 | 27/28 |
| Opener missing and voice 1 | 2/2 |

## Reading notes

- The split frame survives the move to production. Every professor clears the
  bar and the overall rate rises from 0.5250 to 0.8500.
- Potions clears only because the bar is "at least 0.50": one lesson question
  scores 1 on both samples. The frame pair for that question is the method-first
  opener, and the judge finds the body generic even when the opener is present.
  This is a content and compliance gap, not a contract regression.
- The two dropped openers are the model ignoring an explicit instruction, not a
  prompt-composition bug: the prompt carries the line and 28 answers use it.
- Practice still uses the integrated card and is 7/10, with Potions 0/2. The
  next slice is practice and feedback, which #370 deliberately left in place.
- The answer route is 10/10 across professors, which is the strongest signal that
  the frame, not the notes, is doing the voice work there.

## RAG metrics

Pending.

## Printed summary

```
Pending.
```
