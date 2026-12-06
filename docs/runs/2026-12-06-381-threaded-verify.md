# Run record: #381 threaded lesson validation and the grounding check

- Date: 2026-12-06
- RAG run: `20261205T220418Z` (threaded validation, citation-tail merge); earlier `20261205T214736Z`, `20261205T214812Z`, `20261205T215038Z` (provenance below)
- Claim calibration: 16 owner-adopted cases, 15/16, Mistral Small
- Browser E2E: 49/49
- Ticket: #381 (validate threaded lessons and show the grounding check); closes #377
- Contract: `three-layer-v1`, frames `voice-frames-v4`
- Fixtures: lesson `de4e373b1acf`; multi-turn `1a86ba5c554d`
- Artifact: `eval/results/rag-20261205T220418Z.json` (local, gitignored); baseline re-pinned to it

## Why

#375 validated only stateless API calls. The web always sends a `thread_id`
for follow-ups, so every web lesson used the memory graph, where the verifier
was deliberately disabled to avoid a multi-turn cascade: a validated, shorter
answer became the next turn's context and changed later comparison drafts.

The check was therefore invisible in the product. #381 validates the current
turn on the memory graph and keeps the unvalidated draft as `context_answer` for
the conversation, so later turns see the same context the unvalidated arm saw.

## What changed

- `AskResult.context_answer` carries the unvalidated draft; the lesson node
  exposes it and `remember_node` stores it as the assistant turn.
- Both the stateless and memory graphs receive the verifier. The RAG report
  carries `verification.threaded=true`.
- The SSE `final` payload carries `verify_status`, `verify_factual`,
  `verify_supported` and `verify_dropped`; non-lesson modes carry null/0.
- `SourcePanel` shows checked, unverified and unchecked states with the pinned
  judge method label. Abstained answers show no check line.
- The claim splitter keeps a citation-only tail attached to its sentence; a
  tail of `[mat:x] [b1-c01-0000].` is no longer a second claim.

## Run provenance

| Run | Result | Why superseded |
|---|---|---|
| `20261205T214736Z` | Validation on; threaded flag not yet reported; binary 0.4000, claim 0.9856, multi-turn unchanged | superseded by the report's threaded flag |
| `20261205T214812Z` | Same metrics with `verification.threaded=true` | superseded by the citation-tail merge |
| `20261205T215038Z` | Claim 0.9952 after the tail merge | superseded by the alphanumeric predicate |
| `20261205T220418Z` | Claim 0.9952, final predicate, baseline pinned | recorded |

## Results

| Metric | Before (#375) | This run |
|---|---:|---:|
| Binary core faithfulness | 0.4000 | 0.4000 |
| Whole-answer guard | 0.2000 | 0.2000 |
| Claim support | 0.9856 | 0.9952 |
| Unsupported claims | 3 | 1 |
| Scope accuracy | 0.9839 | 0.9839 |
| Citation recall | 0.9808 | 0.9808 |
| False refusal | 0.0000 | 0.0000 |
| Citation validity / source hashes | 1.0 / 1.0 | 1.0 / 1.0 |
| Mean words / length violations | 191 / 12 | 192 / 12 |
| Multi-turn citation accuracy | 0.6364 | 0.6364 |
| Multi-turn comparison accuracy | 0.2500 | 0.2500 |
| Multi-turn false refusal | 0.0606 | 0.0606 |
| Context contamination | 0 | 0 |

The threaded metrics are unchanged, which is the point of the context draft.
The run is a fresh generation. Claim support moves from 206/209 to 208/209
(0.9856 to 0.9952); the splitter change is covered by a unit test but is not
isolated in this run. The binary judge is unchanged and independent.

The claim calibration is still 15/16 with zero parse failures; the one
disagreement is the known lenient `cal-02` miss.

## UI states

| Status | Shown |
|---|---|
| `checked` | "Checked: N factual sentences, all supported by the cited notes." when nothing is dropped, or "Checked: X of Y factual sentences supported; N unsupported removed."; plus "Checked by a pinned judge against the cited notes; not a guarantee." |
| `unverified` | "Unverified: the grounding check was unavailable for this answer." |
| `unchecked` | "Not checked: this lesson was served without the grounding check." |
| null / abstained | no line |

The E2E lesson answer asserts the checked line and the method label.

## Gate

The baseline is re-pinned to this run, with `verification.threaded=true` in the
fixture comparison. `scripts/run_rag_eval.py --check` passes; the corpus gate
passes. A run with `OWL_GROUNDING_VERIFY` off now reports a fixture mismatch instead of
hiding behind a metric delta. A wiring regression is covered by the graph test,
not by the report.

## Production

The deploy and a production smoke follow the merge. The smoke should confirm a
threaded lesson returns one buffered token, the check fields in `final`, and
the line in the sources panel.

## Printed summary

```
run_id: 20261205T220418Z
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
  mean words=192 max=312 at-or-over-limit=12
  judged=30 faithfulness=0.4000 whole=0.2000
  claims judged=30 support=0.9952 unsupported=1 parse failures=0
  grounding verify: {'enabled': True, 'threaded': True, 'claim_judge': 'mistralai/mistral-small-3.2-24b-instruct', 'model': 'mistralai/mistral-small-3.2-24b-instruct', 'min_support': 0.3}

multi-turn
  conversations=17 turns=36
  query accuracy=1.0000 mode accuracy=0.8889
  citation accuracy=0.6364 false refusal=0.0606
  abstention accuracy=1.0000
  referral target accuracy=0.0000 comparison accuracy=0.2500
  context contamination=0

errors: 0
```
