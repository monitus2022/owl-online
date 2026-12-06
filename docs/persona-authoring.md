# Persona authoring

This is the brief-driven pipeline for professor persona cards (#297). The
runtime still reads committed TOML cards; the model only drafts them offline.

## Principles

- A human writes the brief with the non-negotiable facts and the voice
  direction.
- A pinned prompt and an approved model draft the copy.
- Deterministic validators and the app's own persona loader check the draft.
- A human reviews the diff, the brief and the persona probes before publishing.
- No model runs when a student chats. The card is static at request time.

Charms (#303), Potions (#312), Transfiguration (#314) and Herbology (#316) are
migrated: each has a brief, a published card and provenance. DADA is the
standalone seed card and is never published through this pipeline.
`python scripts/author_persona.py check` passes with no legacy warning. DADA is
outside the pipeline by design, so it is not a migration candidate and does not
block `--strict`; strict passes with the four migrated cards.

## Layout

| Path | What it is |
|---|---|
| `config/personas/spine.toml` | The shared school facts, boundaries, exam refusals, policy meta topics and abstention refusal |
| `config/personas/briefs/<subject>.toml` | Human-authored seed for one persona |
| `config/personas/<subject>.toml` | The live card, a delta merged over the spine |
| `config/personas/provenance/<subject>.json` | Brief/card hashes, model, prompt version and reviewer |
| `config/personas/drafts/<subject>.toml` | A generated draft, never loaded by the app |
| `config/personas/examples/charms.toml` | A complete example brief. `check` validates its brief contract but does not pair it with a card or provenance; a migration brief must describe the existing reviewed card and use its live professor, not this illustrative name. |
| `app/agent/persona_authoring.py` | Brief schema, prompt, JSON parser, TOML renderer, validators, provenance |
| `scripts/author_persona.py` | The generate, validate, check and publish CLI |
| `tests/test_persona_authoring.py` | Contract and validator tests |

The DADA card is `config/persona.toml` and remains the standalone seed and the
anchor voice. The merged pipeline does not publish DADA, and the voice fields
and example requirement apply to the four merged cards; DADA would need a
full-card mode.

## Brief fields

A brief fixes the facts; the model writes the voice. See the example for a
complete file.

| Field | Meaning |
|---|---|
| `subject` | The taxonomy key, for example `charms` |
| `name`, `address`, `role`, `subject_title` | The fixed identity; copied into the card |
| `background` | Three to five original facts about the professor |
| `voice` | Voice direction for the generated meta lines; abstain is copied from the spine, while greeting and personal are written in the card's voice |
| `tone`, `pacing` | Optional per-card overrides; omitted, the card inherits the shared spine values |
| `humour`, `signature`, `pet_peeve` | Optional voice settings; copied into the card register when supplied |
| `stance` | The fixed teaching stance; copied into the card |
| `teaching` | How the professor teaches, corrects and sets practice |
| `relationships` | Original relationships to the other founders |
| `examples` | Two to six example lines that show the voice; when voice fields are supplied, the card copies two or three into `register.examples` |
| `avoid` | Things the generated copy must not do |
| `facts` | Fixed fact ids and values; the model copies them |
| `templates` | Fixed templates; every placeholder must resolve to a fact |

A brief that names a canon staff member, omits facts or templates, or points a
template at a missing fact is rejected before generation. The shared spine also
contributes a `subject_scope` template, so a merged card's facts must include
`subject` and `subject_scope` (the live cards do) as well as the professor's own
facts.

## Card register

The generated `[register]` table carries `stance` and, when the brief supplies
voice fields, `tone`, `pacing`, `humour`, `signature`, `pet_peeve` and
`examples`. The generator copies the voice fields character-for-character; the
validator rejects a field the brief omits, a mismatched value, or an example line
the brief does not contain. `tone` and `pacing` override the shared spine
defaults at merge time; the boundaries, school facts, exam refusals and scripted
policy copy stay with the spine and cannot be overridden. `Persona.voice_lines()`
reads the merged values into the answer, lesson, practice and feedback prompts.

## Commands

Print the pinned prompt without a model call:

```text
uv run python scripts/author_persona.py generate \
  --subject charms \
  --brief config/personas/examples/charms.toml \
  --dry-run
```

Generate a draft (requires the configured provider and model access):

```text
uv run python scripts/author_persona.py generate --subject charms
```

The default draft and sidecar are `config/personas/drafts/charms.toml` and
`config/personas/drafts/charms.json`. `--out` must stay under
`config/personas/drafts/` and end in `.toml`; the command cannot write a live
card, the spine or another repository file.

Validate a draft or a live card against its brief:

```text
uv run python scripts/author_persona.py validate --subject charms \
  --card config/personas/drafts/charms.toml
```

Check every brief/card/provenance set (CI):

```text
uv run python scripts/author_persona.py check
uv run python scripts/author_persona.py check --strict
```

Publish a reviewed draft:

```text
uv run python scripts/author_persona.py publish --subject charms \
  --reviewer "Owner Name"
```

`config/personas/drafts/` is gitignored: the draft and its sidecar stay local,
and provenance records the draft hash so a reviewer can confirm the published
card matches the reviewed draft.

- `publish` uses the canonical `config/personas/briefs/<subject>.toml`; a
  `--brief` path outside `briefs/` is refused, so an illustrative example cannot
  replace a live professor.
- If the live card already belongs to a different professor, the command refuses
  unless `--replace-identity` is passed.
- It validates the merged card and provenance, verifies the recorded prompt and
  spine hashes, writes the live card and records the reviewer and the final card
  hash. The human still reads the diff and commits it. The command refuses
  `dada`.

## The generated JSON

The model returns one object:

- `identity`: exactly `name`, `address`, `role`, `subject`, copied from the brief.
- `register`: `stance` and the brief's `tone`, `pacing`, `humour`, `signature`,
  `pet_peeve` and two or three `examples`, copied from the brief.
- `meta`: exactly `identity`, `scope`, `subject`, `professor`, `boundaries` and
  `greeting`. `identity`, `scope`, `subject` and `professor` carry three to
  five variants; `boundaries` keeps exactly the three reviewed shapes.
  `greeting` is written in the professor's voice. The shared exam, syllabus,
  grading, school and auror topics come from the spine.
- `personal`: written in the professor's voice, with the same acknowledgement
  and redirect job.
- `abstain`: copied from the spine unchanged; the refusal is shared policy copy.
- `facts` and `templates`: copied from the brief.

The draft delta never carries the top-level `[boundaries]` policy, school or the
shared policy meta topics; those stay in the spine. It carries the required
`meta.boundaries` subject guidance, and its own `meta.greeting` and
`personal.response`; the validator rejects a paraphrased `abstain.response`.

## Validation

`generate` checks the draft before writing it. `validate` and `check` load the
merged card through `app/agent/persona.py`, so the same rules that protect
startup protect the review.

The checks include:

- required identity, stance, facts and templates match the brief exactly;
- the card delta does not add the spine sections or keys: no top-level
  `[boundaries]`, no `identity.school`, and no shared policy meta topic;
- shared spine facts and templates are unchanged; only `professor.background`
  is overridable;
- every generated meta topic and the personal reply have the required count;
  `abstain` matches the spine, while `greeting` and `personal` are the card's
  own;
- every greeting variant mentions preparation, and every personal variant keeps
  the teacher/not-counsellor boundary, qualified help and a return to the work;
- no two `meta.subject` or `meta.scope` variants share the same opening;
- the merged loader rejects a card that overrides a shared section, a shared
  policy meta topic or the abstention refusal, so the check and runtime agree;
- every background line's proper nouns reach `meta.professor`, so the Ministry
  scheme or the Auror Office cannot be dropped;
- every `meta.scope` variant leaves the other four departments to colleagues,
  and no `meta.subject` variant says who teaches the subject;
- no empty or duplicate variants;
- variant length bounds;
- no placeholders, HTML, URLs, model or provider wording, or canon names in
  the prose, address, role, facts or templates;
- the loader's own required boundaries, meta topics, facts and templates;
- the brief and card hashes, the recorded prompt version/hash, the spine hash
  and a non-empty reviewer in provenance.

The model does not decide the facts. A changed name, address, role, subject,
stance, fact or template is a validation failure, not a prompt suggestion.

`generate` retries when a draft fails, feeding the exact problems back to the
model; a draft that still fails is never written. The retry is a convenience,
not a weaker gate: the same checks run in `validate`, `publish` and `check`.

## Persona review

Before publishing a card, run:

```text
uv run pytest tests/test_persona_authoring.py tests/test_personas.py tests/test_persona.py tests/test_persona_graph.py
uv run pytest eval/
uv run python scripts/author_persona.py check
uv run python scripts/run_persona_eval.py --voice --samples 3
```

`eval/persona/` holds the persona conformance suite that CI runs; every card
copy change needs it, not only a change to the answer prompt. The voice run is
a host gate: it needs the published packs and the local embedder, and the strict
0.55 overall and 0.50 per-professor bar is recorded in `eval/README.md`. A full
RAG eval run needs a record under `docs/runs/`; a `--check` gate does not.

Review checklist:

- The brief's facts are original and consistent with the subject.
- Every variant says the same thing; no new facts, advice or exam details.
- The voice fits the professor and differs from the other cards.
- `tone` and `pacing` are set or deliberately inherited; `humour`, `signature`,
  `pet_peeve` and `examples` are present only when reviewed.
- The shared boundaries and school facts are unchanged.
- The generated copy and the fixed address, role, facts and templates do not
  name a canon figure.
- The persona probes pass for identity, scope, school, exam, boundaries,
  greeting, personal, abstain and off-subject questions.
- The diff is small enough to read; the provenance names the reviewer.
- The docs card (`docs/personas.md`) is updated in the same change.

## Migration and future subjects

Charms is the worked example, and all four non-DADA cards are now migrated.
For a future revision or a new subject, do not regenerate a family of cards at
once: write one brief that describes the reviewed card, generate, compare the
diff, review and publish. Then repeat.

A new subject still needs the product wiring: the subject key in the taxonomy,
`PERSONA_SUBJECTS`, the venue entry and the frontend copy. The authoring
pipeline writes the card, but it does not make a new subject loadable. That is
a follow-up.

## Notices

The abstain and off-pack notices can be generated from the same brief as
reviewed variants. Choose one owner: the persona card or a frontend copy module.
Do not keep a persona line in the card and a different generic line in the UI.
The runtime selection should be deterministic or randomly chosen from the
reviewed set, never generated per request.

The room chrome follows the same rule (#355). The persona layer owns everything
said in a turn: identity, the greeting reply, the personal reply and teaching,
with refusals and policy copy inherited from the shared spine.
`web/src/data/subjects.ts` owns only the static
first-turn greeting, abstain note and Ask placeholder in each subject's `room`
block; `web/src/copy/chat.ts` composes them with the shared contract sentences.
`tests/test_presets.py` fails if a room line is also a card string. A new or
revised card updates the scripted copy in the card; the room block changes only
when the room's own chrome changes.
