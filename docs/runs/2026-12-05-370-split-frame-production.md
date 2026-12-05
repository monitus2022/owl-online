# Run record: #370 production split-frame voice

- Date: 2026-12-05
- Run ids: voice pending, RAG `20261205T084058Z` (gated), rejected attempts `20261205T083229Z`, `20261205T083613Z`
- Ticket: #370 (production split-frame prompt for lesson and answer)
- Config: `persona-voice` (samples 2), `rag-eval`
- Fixture: `eval/persona/fixtures/voice.jsonl`, SHA-256 `e08de5cd058b`; lesson fixture `de4e373b1acf`, multi-turn `1a86ba5c554d`
- Frame bank: `config/voice_frames.toml`, version `voice-frames-v3`
- Artifact: `eval/results/persona-<run>.json`, `eval/results/rag-20261205T084058Z.json` (local, gitignored)

## Configuration

| Field | Value |
|---|---|
| Voice generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.7 |
| Voice judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| RAG generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.0 |
| RAG judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| Samples | 2 per voice scenario; 30 judged lesson items |
| Candidate prompt | Split frame: reviewed opener and closer around the neutral grounded core, with the card grounding rules |
| Baseline prompt | Pre-#176 tone suffix |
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

## Three RAG attempts

The first attempt is kept because it found a defect that the #368 spike could
not see: the spike checked citations, source hashes, boundary and style, but not
lesson faithfulness.

| Attempt | Prompt | Faithfulness | Citation recall | Mean words | Length violations |
|---|---|---:|---:|---:|---:|
| 1 `20261205T083229Z` | v2 frames, no card rules | 0.1333 (4/30) | 0.9808 | 194.6 | 9 |
| 2 `20261205T083613Z` | v2 frames + card rules | 0.1333 (4/30) | 0.9808 | 195.0 | 9 |
| 3 `20261205T084058Z` | v3 voice-only frames + card rules | 0.2000 (6/30) | 0.9712 | 193.8 | 8 |

Reference: the integrated prompt is `20261204T113640Z` at 0.2333 (7/30), and the
pinned baseline is 0.1333 (4/30).

Attempt 1 dropped the card's shared name, advice, record and exam rules because
the frame replaced the whole persona preamble. Attempt 2 restored them and
faithfulness did not move, which ruled that out. Attempt 3 rewrote the bank: the
v2 openers contained truth-apt claims ("A potion is a set of exact quantities,
not a mood"), and the faithfulness judge counts an unsupported claim as
unfaithful even when the body cites its notes. The v3 bank uses imperatives,
prohibitions and questions, and faithfulness returns to within one answer of the
integrated prompt.

## RAG (gated)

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

The gate passes. Lesson faithfulness gains 0.0667 over the pinned baseline and
is one answer below the integrated prompt; at n=30 that difference is within
noise. The frame also cuts the length violations from 19 to 8 and improves the
multi-turn citation and comparison scores.

## Voice match

Pending.

## Judge calibration

Pending.

## Frame compliance

Pending.

## Reading notes

- The production frame does not cost lesson grounding once the frame lines stop
  asserting facts. The trade the gate found was content, not architecture.
- The first two attempts are the evidence for that claim. Without the RAG
  faithfulness judge, #368's deterministic checks would have shipped a prompt
  that put an unsupported sentence in every lesson answer.
- Lesson faithfulness remains weak in absolute terms at 6/30. It is the highest
  priority open number on the project, and it belongs to a grounding slice, not
  to this voice slice.
- The frame improves the length budget, which the integrated prompt had pushed
  to 19 violations in #342.

## Printed summary

Pending.
