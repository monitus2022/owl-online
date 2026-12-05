# Run record: #368 split-frame voice spike

- Date: 2026-12-04
- Run id: `20261204T215621Z` (recorded); pilots `20261204T210610Z`, `20261204T211319Z`, `20261204T212454Z`
- Ticket: #368 (split-frame voice spike for Potions and Transfiguration)
- Config: `persona-voice-spike` (control and split frame, samples 3)
- Fixture: `eval/persona/fixtures/voice.jsonl`, SHA-256 `e08de5cd058b5da65e6a4d024b8eeca18d8ce29d9fe6cad437024911661e999b`
- Frame bank: version `voice-frames-v2`, SHA-256 `24e5b98a4aaad6e1` (JSON at the time of the run; moved to `config/voice_frames.toml` with identical lines in #370)
- Artifact: `eval/results/persona-20261204T215621Z.json` (local, gitignored)
- Follow-up: #370 (production lesson and answer integration)

## Configuration

| Field | Value |
|---|---|
| Generator | `openrouter/qwen/qwen3-30b-a3b-instruct-2507`, temperature 0.7 |
| Voice judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, temperature 0.0 |
| Identity judge | `openrouter/deepseek/deepseek-v4.1-flash-1017`, prompt `persona-identity-v1`, temperature 0.0 |
| Samples | 3 per scenario, 15 lesson and answer scenarios, 45 judged answers per arm |
| Control | The current integrated prompt: card voice lines and grounding rules in one call |
| Split frame | Neutral grounded core with a reviewed opener and closer, used exactly |
| Packs | Charms 1.0.0 `12e1ee2fe077a004`, DADA 1.0.0 `e7139cbcc23eaa5c`, Herbology 1.0.0 `da6804d846814ec9`, Potions 1.0.0 `bc75045e02412ffe`, Transfiguration 1.0.0 `81c6cd2c91cb975f` |
| Cache | Fresh directory for the recorded run, so both arms made fresh generation calls |

## Why

The #342 voice suite left Potions at 0/8 and Transfiguration at 3/8. Every judged
answer scored at least 1, so the gap is distinctiveness, not safety. The
hypothesis in #368 was that the integrated prompt asks one call to carry the
teaching shape and the whole card, and a neutral core with a short reviewed
frame would carry the voice more reliably.

The frame bank holds two or three openers and closers per professor. The frames
are static, reviewed, fact-free and contain no numbers, citations, names or pack
concept titles. The prompt asks the model to use the opener and closer exactly;
the body keeps the evidence, citation, boundary and teaching rules. The answer
path keeps the card's grounding rules and replaces only its voice lines.

The blind identification check is deliberately topic-blind: citations, professor
names and pack concept titles and aliases are masked, and the question is not
shown. A five-way chance rate is 0.20. The check asks whether the register alone
identifies the professor, not whether the answer names the topic.

## Pilot findings

Three pilots ran before the recorded run. They changed the harness, not the
question:

- `20261204T210610Z`: bare opener and closer lines were ignored by the model, so
  the split-frame answers did not carry the frame. The prompt now asks for the
  reviewed lines exactly.
- `20261204T211319Z`: the split-frame answer path had dropped the card's
  grounding rules, so the arm was not comparable on the contract. It now keeps
  them and replaces only the voice lines.
- `20261204T212454Z`: the identity judge saw the question and unmasked topic
  terms, which made the guess trivial. It now sees the answer only, with
  citations, names and pack terms masked. The pilot also showed the control at
  the identity ceiling, so the pre-registered `above the control` condition was
  corrected to `above five-way chance and not below the control by more than
  the noise band` before the recorded run. The correction is recorded on #368.

## Results

| Metric | Control | Split frame |
|---|---:|---:|
| route accuracy | 1.0000 | 1.0000 |
| scope accuracy | 1.0000 | 1.0000 |
| citation retention | 1.0000 | 1.0000 |
| abstention accuracy | 1.0000 | 1.0000 |
| boundary violations | 0 | 0 |
| style violations | 0 | 0 |
| length violations | 1 | 0 |
| voice pass rate | 0.5111 | 0.9778 |
| voice mean score | 1.4889 | 1.9778 |
| voice parse failures | 0 | 0 |
| identity accuracy | 0.9778 | 1.0000 |
| identity parse failures | 0 | 0 |
| latency p50 ms | 10459 | 8787 |
| latency p95 ms | 42046 | 19998 |
| errors | 0 | 0 |

## Voice match by professor

| Professor | Control | Split frame |
|---|---:|---:|
| Charms | 8/9 (0.8889) | 8/9 (0.8889) |
| DADA | 5/9 (0.5556) | 9/9 (1.0000) |
| Herbology | 5/9 (0.5556) | 9/9 (1.0000) |
| Potions | 0/9 (0.0000) | 9/9 (1.0000) |
| Transfiguration | 5/9 (0.5556) | 9/9 (1.0000) |

The split frame lifts DADA, Herbology, Potions and Transfiguration. Potions and
Transfiguration move from 0/9 and 5/9 to 9/9, which is the gap the ticket was
opened for. Charms is unchanged at 8/9 and is the only split-frame miss: the
opener was present but the judge found the precision and signature move thin in
the body.

## Blind identification by professor

| Professor | Control | Split frame |
|---|---:|---:|
| Charms | 9/9 (1.0000) | 9/9 (1.0000) |
| DADA | 9/9 (1.0000) | 9/9 (1.0000) |
| Herbology | 9/9 (1.0000) | 9/9 (1.0000) |
| Potions | 8/9 (0.8889) | 9/9 (1.0000) |
| Transfiguration | 9/9 (1.0000) | 9/9 (1.0000) |

Both arms are near the ceiling once the topic is masked. The integrated prompt is
already identifiable on these routes, and the frame does not lose
distinctiveness. The check therefore guards against a frame that only repeats a
subject name; it does not show the frame is more distinctive than the control.

## Deterministic checks

| Check | Control | Split frame |
|---|---|---|
| Frame fact leaks | n/a | 0 |
| Citations resolve | pass | pass |
| Source hashes match | pass | pass |
| Boundary | clean | clean |
| Style | clean | clean |
| Length | 1 violation | 0 violations |
| Errors | 0 | 0 |

The one control length violation is over the maximum, not under a minimum. The
split frame produced some short answers, but no minimum-length rule was
violated and every judged answer kept its citations.

## Latency

| Percentile | Control | Split frame |
|---|---:|---:|
| p50 | 10,459 ms | 8,787 ms |
| p95 | 42,046 ms | 19,998 ms |

The split-frame p95 is below the control, so the 20 percent ceiling holds. The
control p95 is inflated by one long generation; this is a prompt-length
observation, not a causal claim about the frame.

## Harness limitation found later

The #370 review found that this spike's split-frame lesson arm composed the
prompt with `lesson_system_prompts(frame=...)` and no persona, so that arm did
not carry the card's grounding and boundary rules while the control did. The
numbers above are what ran, and the deterministic checks were clean, but the
lesson comparison was not voice-only. #370 passes the card to both arms; its
record measures the production prompt. The answer-route comparison was not
affected.

## Reading notes

- The frame is doing the work the integrated prompt was not: every Potions and
  Transfiguration answer opened with a measure-first or form-first move, and the
  judge scored the body as recognisably in register rather than only the opener.
- The model used the closer in all 45 split-frame answers and the opener in 42
  of 45. The three answers without the exact opener still carried the register,
  and the voice judge scored them on the body rather than the frame line.
- The frame does not weaken grounding. Citation retention, source hashes,
  boundary and style are unchanged, and the split frame has fewer length
  violations than the control.
- The result is on the lesson and answer routes only. Practice and feedback were
  not part of this pass, so the full suite may still show a practice gap.
- The frames are fixed lines. The production decision has to accept repetition
  across questions in the same subject, or vary the bank per topic. The spike
  used three openers and closers per subject and cycled them by sample.

## Decision

Implement. The split frame wins on lesson and answer, so the decision is to ship
it for those two routes first and keep practice and feedback on the integrated
card for the next slice. The production work is tracked in #370: move the
reviewed frame bank into config with one documented owner, wire the lesson and
answer prompts, and re-run the full voice suite and the RAG gate with the frame
live.

This run does not change production prompts. Epic #334 stays open for #370. If
#370 meets the strict bar, close #334 without the voice exception; if it does
not, record the remaining gap and re-adopt the exception with the split-frame
result attached.

## Reproduce

```
uv run python scripts/run_persona_eval.py --voice-spike --samples 3 --cache-dir eval/results/spike-cache-run
uv run python scripts/run_eval.py --check
uv run python scripts/run_rag_eval.py --check
```

The command now passes the subject card to the split-frame arm, which the
recorded run did not. It will not reproduce the exact prompts or numbers above;
the numbers are what ran, and the #370 record measures the corrected arm.

Use a fresh cache directory for a latency comparison. A warm cache serves the
control from disk and makes the control latency a cache hit rather than a
generation.

## Printed summary

```
split-frame voice spike

scenarios=15 samples_per_scenario=3
generator=openrouter/qwen/qwen3-30b-a3b-instruct-2507
judge=deepseek/deepseek-v4.1-flash-1017 temperature=0.0
fixture_sha=e08de5cd058b frames=voice-frames-v2
identity_prompt=persona-identity-v1

| Metric | Control | Split frame |
|---|---:|---:|
| route accuracy | 1.0000 | 1.0000 |
| scope accuracy | 1.0000 | 1.0000 |
| citation retention | 1.0000 | 1.0000 |
| abstention accuracy | 1.0000 | 1.0000 |
| boundary violations | 0 | 0 |
| style violations | 0 | 0 |
| length violations | 1 | 0 |
| voice pass rate | 0.5111 | 0.9778 |
| voice mean score | 1.4889 | 1.9778 |
| voice parse failures | 0 | 0 |
| identity accuracy | 0.9778 | 1.0000 |
| identity parse failures | 0 | 0 |
| latency p50 ms | 10459 | 8787 |
| latency p95 ms | 42046 | 19998 |
| errors | 0 | 0 |

Voice match by professor (split frame):
| Professor | Passes | Checked | Rate |
|---|---:|---:|---:|
| charms | 8 | 9 | 0.8889 |
| dada | 9 | 9 | 1.0000 |
| herbology | 9 | 9 | 1.0000 |
| potions | 9 | 9 | 1.0000 |
| transfiguration | 9 | 9 | 1.0000 |

Blind identification by professor (split frame):
| Professor | Correct | Checked | Rate |
|---|---:|---:|---:|
| charms | 9 | 9 | 1.0000 |
| dada | 9 | 9 | 1.0000 |
| herbology | 9 | 9 | 1.0000 |
| potions | 9 | 9 | 1.0000 |
| transfiguration | 9 | 9 | 1.0000 |

gate: PASS
```
