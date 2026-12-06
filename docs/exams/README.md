# Exam bank artifacts

The exam bank is the offline pool a paper is sampled from. The paper and attempt
records are served from the same SQLite store (#193); #38's separate
paper/question model was superseded by the bank-plus-attempt design.

## Scope and status

The exam pipeline is delivered and live. The tickets that scoped it (#38-#42)
are closed trackers for delivered work, not open features.

- There is no stored per-paper `ExamFormat` or `Exam` record and no request-time
  generation. A paper is sampled from the published bank at attempt start.
- The served paper is 6 MCQ (3 marks each) and 4 short answers (8 marks each), 50
  marks at the defaults, with a 60-minute advisory duration; the counts and
  duration come from `OWL_EXAM_MCQ_COUNT`, `OWL_EXAM_SHORT_COUNT` and
  `OWL_EXAM_DURATION_MINUTES`. The paper is untimed.
- `long_answer` is not a bank kind (`BANK_KINDS` is `mcq` and `short_answer`), so
  it cannot be authored or served.
- The judge loses criteria for an answer that leans on non-canon material; it
  does not emit a separate "not supported by the set texts" message. Canon tier
  is enforced at the item (`BankItem.canon_tier` must be primary) and at the pack
  (a material carrying source refs must be primary), so non-primary evidence
  cannot become an item.
- Per-user attempt history follows auth (#35); attempts are session-scoped today.
- Historical run records that defer a decision to #40 are superseded by #275,
  #279 and #281; #40 is closed as completed.

## Layout

```text
data/exams/<subject>/
    manifest.toml   bank version, pack pins, generator and judge config, counts
    bank.jsonl      one BankItem per line

data/exams/exams.db SQLite serving copy imported from the validated JSONL,
    plus the attempts and attempt_questions tables written at serve time

docs/exams/<subject>-<version>.md
    structure-only record: counts, ids, coverage and validation summary
docs/exams/<subject>-<version>.manifest.toml
    committed snapshot of the published manifest (no prose)
```

The JSONL is the authoring source. The SQLite store is a deterministic import,
not a second source of truth. Both live under `/data`; question prose and
evidence quotes are not committed. The published snapshot under `docs/exams/`
is structure only.

## Records

| Record | Purpose |
|---|---|
| `BankManifest` | subject, tier, version, status, built_at, reviewed_at, pack version and fingerprint, index text hash, generator model, temperature and prompt version, judge model, temperature and prompt version, MCQ and short-answer counts |
| `BankItem` | one question: id, kind, prompt, topic, concepts, material id, source refs, evidence snapshot, difficulty, marks, rubric, required points, model answer, options and correct option id for MCQ, rationale, review status, prompt version |
| `McqOption` | one stored option: option id and text |
| `RubricCriterion` | criterion id, description and maximum marks |
| `ShortAnswerKey` | golden answer, 2-3 required points and the rubric for one short answer |
| `EvidenceSnapshot` | chunk id, book, chapter, quote, text hash and index text hash captured at generation time |

MCQ items store at least six options and exactly one correct option. A second
correct option is structurally impossible because the item stores one
`correct_option_id` and option ids are unique. A paper view serves four options:
the correct option plus three random distractors. The client never receives the
correct option id or the other two options.

Short-answer items store a 2-3 sentence, 25-80 word golden answer, 2-3 required
points and a rubric that sums to 8 marks. The rubric must include `correctness`
and `completeness` criteria. The judge compares the student answer with the
golden answer and the rubric.

## Question scope

Questions test the subject, not the plot. They ask about spells, creatures,
defences, mechanisms, limits, comparisons and application: what a spell does,
when it works, what it cannot do, and what danger it protects against. They do
not ask about plot events, character biography or classroom anecdotes. A scene
can supply the evidence for a concept question, but the question must stand on
the subject concept and the evidence, not on knowing the story.

Neither the prompt nor the golden answer may name a character, house, book or
scene, and a student must not need story knowledge to answer. Write "a caster",
"a target" or "a learner" instead of a named person. Evidence may quote a scene;
the item restates the concept in general terms. An item that only makes sense
after reading the cited scene is rejected, however well grounded its evidence.

Exam administration and classroom pedagogy are not bank content. Items do not
ask about papers, practicals, lessons, teachers, revision or school rules: the
student is already sitting the assessment, so those items test the setting
rather than the subject. They ask about the underlying charm concept instead.
The authoring script enforces both rules with a character, scene and pedagogy
denylist.

## Grading

MCQ answers are scored deterministically by option id; no model call. Short
answers are judged in one call per attempt against the stored golden answer,
rubric and evidence. The judge is pinned by the bank manifest: model,
temperature 0, prompt version and per-item rubric version. It must be a
different family from the generator.

The judge returns a `results` object keyed by item id. Every criterion must
appear once, `0 <= awarded <= max_marks`, the total must be the sum, and
evidence ids must be a subset of the item's source refs. A malformed or
incomplete response gets one retry for the affected questions; a second failure
sets `needs_review` and never a silent zero.

Totals and bands are computed by code. The bands are percentage-based:
O at least 90 percent, E at least 80, A at least 70, P at least 50, D at least
30, and T below 30. Grading results are cached by bank version, item id, answer
hash, rubric content and judge configuration under
`data/exam_judge_cache.jsonl` (gitignored).

The published DADA bank's live probe is
`docs/exams/dada-1.0.0-grading-probe.md`. The bank eval and judge calibration
are `eval/exam/` (#191), run with
`uv run python scripts/run_exam_eval.py`; the record is
`docs/runs/2026-11-09-191-dada-bank-eval.md`.

The Charms, Potions, Transfiguration and Herbology banks 1.0.0 are recorded at
`docs/exams/charms-1.0.0.md`, `docs/exams/potions-1.0.0.md`,
`docs/exams/transfiguration-1.0.0.md` and `docs/exams/herbology-1.0.0.md`. They use the subject-neutral
`owl-bank-judge-v3` prompt; DADA keeps `dada-bank-judge-v2` so its calibration
record stays reproducible. The grader accepts both pins and selects the
matching system prompt.

All five banks have committed calibration sets and records:
`eval/exam/fixtures/calibration.jsonl` (DADA) plus
`calibration-charms.jsonl`, `calibration-potions.jsonl`,
`calibration-transfiguration.jsonl` and `calibration-herbology.jsonl`, with
records under `docs/runs/`. Select a subject with
`uv run python scripts/run_exam_eval.py --subject charms`; the script resolves
the bank and calibration file and keeps the DADA coverage targets off for other
subjects.

## Serving

The serving routes read the published bank from `data/exams/exams.db`, never the
JSONL:

| Route | Behaviour |
|---|---|
| `GET /v1/exams` | paper descriptor: 10 questions, 6 MCQ, 4 short answers, 50 marks, untimed |
| `POST /v1/exams/{paper_id}/attempts` | sample 6 MCQ and 4 short answers, persist them, return the attempt view |
| `GET /v1/attempts` | graded attempts for the current session, newest first, no question detail |
| `GET /v1/attempts/{attempt_id}` | the same persisted view on a reload |
| `POST /v1/attempts/{attempt_id}/grade` | deterministic MCQ plus one judge call, then the deterministic band |
| `DELETE /v1/attempts` | delete the current session's attempts; returns the deleted count |
| `DELETE /v1/attempts/{attempt_id}` | delete one attempt, including an ungraded paper; 404 for another session |

The paper id is `<subject>-<version>`, so the served papers are `dada-1.1.0`,
`charms-1.0.0`, `potions-1.0.0`, `transfiguration-1.0.0` and `herbology-1.0.0`. Each venue requests its own subject; the API default stays
`OWL_EXAM_SUBJECT`. DADA 1.0.0 remains in the store for attempts that already
reference it. A sampled MCQ serves the correct option and three random
distractors in a shuffled order; the correct option id stays on the persisted
attempt and is never in the pre-submission view. The attempt view contains no
golden answer, rubric or evidence either.

Served papers are untimed practice. The descriptor carries `timed: false` and
`duration_minutes` is advisory only: the server starts no clock, does not
expire an attempt, and grades a late submission exactly like an immediate one.

The attempt is persisted before it is returned, so a reload is stable and a
repeated grade returns the stored result without a second judge call. Grading
also stores the submitted answers with the grade so a result can be audited.

- The grade response carries the MCQ key, per-question marks, model answer,
  feedback, criteria and the band.
- `model_answer` is the stored, reviewed expected answer, not a runtime
  generation; the web client labels it as the expected answer.
- For a short answer, the judge's `feedback` is a short comment the web client
  presents as the professor's note speaking to the student; a blank answer uses
  the deterministic no-answer text as the note.
- Each criterion `reason` is shown as a marking note. MCQ feedback is the
  deterministic grader text, and a kept-back answer shows its state in place of
  the note.
- The judge prompt itself is unchanged. An unresolved judge result sets
  `needs_review` and leaves the total and band null.

Attempts are scoped to the signed anonymous session cookie. The list route
returns only the current session's graded attempts, and fetching or grading
another session's attempt is a `404`. The cookie lasts 24 hours from first
issue, so the history is browser-session history, not cross-device history;
auth (#35) later claims these rows and moves the limit to a user id. The
frontend reads the list route instead of localStorage.

Attempts are capped per session at three per day anonymous and five per day
signed-in, with a separate nine-per-day per-IP cap; over a cap is `429` with
`Retry-After`. The signed-in path is reserved for auth (#35), so the route
currently admits everyone as anonymous.

- The exam limiter is separate from the chat limiter.
- The exam judge is built from each bank's pinned judge model at startup, so a
  bank that pins a different model is graded by its own adapter rather than the
  `OWL_EXAM_SUBJECT` one.
- Adapters are built for the most recently imported published version of each
  subject, which is the version serving selects.
- A missing judge configuration for a bank leaves its papers serving and returns
  `503` for its grades. A provider failure during grading is `502`.

Serving settings: `OWL_EXAM_STORE_PATH` (default `data/exams/exams.db`),
`OWL_EXAM_JUDGE_CACHE_PATH` (default `data/exam_judge_cache.jsonl`),
`OWL_EXAM_SUBJECT` (default `dada`), `OWL_EXAM_MCQ_COUNT` (6),
`OWL_EXAM_SHORT_COUNT` (4), `OWL_EXAM_DURATION_MINUTES` (60, advisory only),
`OWL_EXAM_ATTEMPTS_PER_DAY_ANONYMOUS` (3),
`OWL_EXAM_ATTEMPTS_PER_DAY_SIGNED_IN` (5) and
`OWL_EXAM_ATTEMPTS_PER_DAY_IP` (9). On the host the store and judge-cache paths
must be absolute and on the writable `/data` volume.

Snapshot, validate and upload the store with
`uv run python scripts/upload_exam_store.py --presign`. It refuses fewer than
five servable subjects, counted as the most recently imported published version per subject, a
bank whose stored item count does not match its manifest, an integrity failure,
or a snapshot carrying local attempts unless `--allow-attempts` is set. The host
install is a separate step: download the short-lived URL to
`/data/exams/exams.db`, verify the printed sha256, then recreate the container
so it reads the store.

## Bank quality notes

The bank eval gates the share of MCQs whose correct option is strictly the
longest at 90 percent and reports the mean length gap. DADA 1.0.0 was at 80
percent with a 1.28-word mean gap; DADA 1.1.0 levels that to 36 percent with a
-0.36-word mean gap, and the independent solver still selects the stored key on
every MCQ and reports 0 ambiguities in the 1.1.0 eval. The "no second defensible
option" check is model-judged and comes from `candidates/exam_eval-1.1.0.json`,
not the older local `verification.json`. The 1.1.0 record is
`docs/runs/2026-11-13-271-dada-1.1.0.md`.

The DADA judge is not bit-stable.

- The 2026-11-13 re-baseline recorded four runs on the frozen set with adjacent
  0.8750-1.0000 and MAE 0.3750-0.5417; one run failed the single-run 0.90 gate.
- DADA defaults to three repeats (`--calibration-repeats 3`) and gates on the
  median. The median run passes at adjacent 0.9583 and MAE 0.4167; all three
  runs passed on that draw, while the #273 probe observed a failure at 0.8750.
  This stabilizes the gate.
- Partial scoring is a known slice: the 4/2 mid-band for Transfiguration and
  Herbology stays diagnostic; #281 tracks the judge work, and a larger held-out
  set is the condition for revisiting.
- A model probe found Qwen3 32B parse-ailing (7/24 cases needed review, retries
  in every pass group) and Mistral Medium no better on exact agreement and
  excluded as closed-weight; the pin stays unchanged
  (`docs/runs/2026-11-13-277-dada-judge-model-probe.md`).
- Records: `docs/runs/2026-11-13-273-dada-calibration-rebaseline.md` and
  `docs/runs/2026-11-13-275-dada-median-calibration.md`.

The partial band is per subject because the rubrics differ.

- DADA and Charms use 3/2; Potions uses 4/2-3; Transfiguration and Herbology
  used only 4/0 (correct core, completeness omitted entirely).
- #279 adds a `partial_mid` case to the last two wherever the completeness
  rubric names two separable elements that the item's required points
  operationalise, scoring the one-element answer 4/2; single-clause rubrics keep
  4/0.
- The mid-band is a diagnostic slice, not part of the gate: the gate keeps the
  24 established cases and the mid-band is reported separately.
- On the gated slice Transfiguration is exact 0.9167, adjacent 1.0000, MAE
  0.0833 (26 cases overall) and Herbology is exact 0.9583, adjacent 0.9583, MAE
  0.0833 (28 cases overall), both from a median of three passes.
- The #279 median mid-band agreement is 0.5000 exact and 0.5000 adjacent on both
  subjects, but the same-prompt #281 baseline drew 0.7500 for Herbology, so even
  the mid-band baseline is session-unstable: the judge awards the half mark (2/4)
  on only part of the one-element answers, and which part varies. That
  instability is why the slice does not gate yet.
- Records: `docs/runs/2026-11-14-279-transfiguration-midband-calibration.md` and
  `docs/runs/2026-11-14-279-herbology-midband-calibration.md`.

| Subject | Partial band | Partial total (of 8) | Mid-band source |
|---|---|---:|---|
| DADA | 3/2 | 5 | `partial` |
| Charms | 3/2 | 5 | `partial` |
| Potions | 4/2-3 | 6-7 | `partial` |
| Transfiguration | 4/0 and 4/2 | 4 and 6 | `partial` and `partial_mid` |
| Herbology | 4/0 and 4/2 | 4 and 6 | `partial` and `partial_mid` |

The 4/2 cases bring the two outliers into the same partial total as Potions and
within one mark of Charms, so the bands are comparable even though the rubric
granularity still differs.

- The gated values above are #279's median; the baseline medians across #279 and
  #281 have been 0.9167-0.9583, and per pass they reach 0.8750, so read them
  with the stability table.
- A 2026-11-14 prompt probe tested two partial-completeness instructions. The
  first moved Transfiguration's two mid-band cases up but moved Herbology's four
  down (0.7500 to 0.5000).
- The second collapsed Transfiguration's gated calibration (exact 0.5833,
  adjacent 0.6667, gate FAIL) and did not improve Herbology. Neither is safe, so
  the pinned prompt and the diagnostic split stay
  (`docs/runs/2026-11-14-281-midband-prompt-probe.md`).

For DADA, the eval also gates a strict one-MCQ and one-short-answer per
material; the 1.1.0 bank has no recorded slot swaps. The calibration gate treats
a gated needs_review as a failure because a reviewed state is not modelled yet;
a mid-band needs_review is reported but does not gate. No recorded run on the
pinned judge has a needs_review.

## Status flow

| Status | Meaning |
|---|---|
| `draft` | records may be incomplete; the importer refuses it unless `--allow-draft` is passed |
| `validated` | the deterministic validator passes; the importer accepts it |
| `published` | every item is reviewed, every pin matches, and the bank may be served |

A published bank must have `built_at` and `reviewed_at` values, a generator
model, temperature and prompt version and a judge model, temperature and prompt
version. An unreviewed item in a published bank is an error. A published version
is immutable in the serving store unless the importer is run with `--force`; a
paper or attempt may already point at its item ids.

## Validation

```text
uv run python scripts/validate_exam_bank.py --subject dada --record docs/exams/dada-1.1.0.md
uv run python scripts/import_exam_bank.py --subject dada
```

The validator checks:

- the source pack is published;
- the manifest subject, tier, pack version, pack fingerprint and index hash
  match the published pack and the current corpus;
- every item resolves to a published pack topic and concept and a reviewed material;
- the item topic matches the material topic and the material's concept is in
  the item's concept set;
- every source ref belongs to the cited material and resolves to a current
  chunk with a matching text hash, quote, book and chapter;
- the evidence snapshot matches one source ref;
- MCQ option count, option uniqueness, correct-option membership, all-of-the-
  above and none-of-the-above rejection, and stored answer-position reporting;
- short-answer golden answer length, correctness and completeness criteria,
  required points, mark total and lexical grounding;
- exact duplicate prompts;
- published status requires reviewed items, built_at and a complete generator
  and judge pin.

The validator reports every problem it can see, not just the first one. The
`--record` output is written only after a successful validation; it contains
counts, ids, topic, concept and difficulty coverage, the review date and the
validation summary, never prompts, golden answers or evidence quotes. The
near-duplicate, independent-verification and review sections are run-specific
and are appended after the command. The 25 + 25 count target and the topic
quotas are authoring gates in #190; this schema validator reports coverage but
does not hardcode the DADA target.

## Source policy

- Only primary, books-scoped canon is exam-gradable.
- Every item cites a published subject material and at least one book source ref.
- Evidence snapshots are stored with the item so a later index rebuild is
  detectable.
- The Lexicon is discovery only; it is never a source ref and its prose is
  never copied.

Related tickets: #187 (epic), #188 (blueprint), #189 (schema), #190 (this
bank), #191 (quality), #192 (grading), #193 (serving).
