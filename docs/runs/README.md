# Run records

One Markdown record per eval run. The CSV is the data; the record is the readable
history of how the RAG strategy moved over the sprint.

## Rules

- Every finished run of `scripts/run_eval.py` gets a record. A run without a
  record does not count as done.
- `run_eval.py --check` produces no run id and needs no record. It gates a run
  that already has one.
- Write it after the run finishes, before closing the ticket.
- One record per run id. Do not rewrite the metrics of a past run; a changed
  configuration is a new record.
- List every run id a ticket used in its record and Runs-table row, including
  superseded iterations, with what it measured and why it was superseded.
  This rule covers the JSON eval artifacts (`eval/results/*.json`); the 15 V2
  CSV runs from 2026-11-04/05/06 predate the convention and are not re-listed,
  since the V2 D1-D7 and multibook records cover those experiments in aggregate.
- An experiment record may cover several run ids when it compares
  configurations; list every id in the table and link the same record.
- Record files are committed. Timestamped CSVs stay local and gitignored, so the
  record must stand on its own without the CSV.
- Add a row to the Runs table below in the same commit.
- Repo docs style applies: headings, lists, tables and code only. No bold, no
  italic.

## Naming

```
docs/runs/YYYY-MM-DD-<ticket>-<slug>.md
```

Example: `docs/runs/2026-11-04-v2-d1-baseline.md`. When the same ticket produces
another baseline, keep the old record and add a suffix: `-r2.md`, `-r3.md`, and
so on.

## Runs

| Date | Ticket | Run id | Config | Overall Hit@5 | Overall F1 | Faithful | Record |
|---|---|---|---|---|---|---|---|
| 2026-11-04 | #76 (V2 D1) | `20261104T131118Z` | `pinned` | 0.58 | 0.22 | 11/15 | [V2 D1 baseline](2026-11-04-v2-d1-baseline.md) |
| 2026-11-04 | #76 (V2 D1) | `20261104T134619Z` | `pinned` | 0.58 | 0.26 | 11/15 | [V2 D1 baseline r2](2026-11-04-v2-d1-baseline-r2.md) |
| 2026-11-04 | #76 (V2 D1) | `20261104T143343Z` | `pinned` | 0.58 | 0.30 | 11/15 | [V2 D1 baseline r3](2026-11-04-v2-d1-baseline-r3.md) |
| 2026-11-04 | #76 (V2 D1) | `20261104T144856Z` | `pinned` | 0.58 | 0.28 | 11/15 | [V2 D1 baseline r4](2026-11-04-v2-d1-baseline-r4.md) |
| 2026-11-04 | #78 (V2 D3) | `20261104T152008Z` | `pinned` | 0.58 | 0.28 | 11/15 | [V2 D3 diagnostics](2026-11-04-v2-d3-retrieval-diagnostics.md) |
| 2026-11-04 | #78 (V2 D3) | `20261104T220147Z` | `pinned` | 0.76 | 0.32 | 12/15 | [V2 D3 baseline](2026-11-04-v2-d3-retrieval.md) |
| 2026-11-05 | #78 (V2 D3) | `20261104T185945Z` | `context` | 0.72 | 0.31 | 12/15 | [Contextual retrieval, rejected](2026-11-05-v2-d3-contextual-retrieval.md) |
| 2026-11-05 | #78 (V2 D3) | `20261104T214110Z` | `4b` | 0.76 | 0.32 | 12/15 | [Retrieval ablations](2026-11-05-v2-d3-retrieval-ablations.md) |
| 2026-11-05 | #78 (V2 D3) | `20261104T214334Z` | `pool-100` | 0.68 | 0.32 | 12/15 | [Retrieval ablations](2026-11-05-v2-d3-retrieval-ablations.md) |
| 2026-11-05 | #78 (V2 D3) | `20261104T214458Z` | `pool-30` | 0.74 | 0.32 | 12/15 | [Retrieval ablations](2026-11-05-v2-d3-retrieval-ablations.md) |
| 2026-11-05 | #80 (V2 D4) | `20261105T093948Z` | `pinned` | 0.76 | 0.32 | 12/15 | [V2 D4 regression check](2026-11-05-v2-d4-agent-foundation.md) |
| 2026-11-05 | #81 (V2 D5) | `20261105T145942Z` | `pinned` | 0.76 | 0.32 | 12/15 | [V2 D5 verify and retry](2026-11-05-v2-d5-verify.md) |
| 2026-11-05 | #81 (V2 D5) | `20261105T150931Z` | `pinned` | 0.76 | 0.32 | 12/15 | [V2 D5 verify and retry r2](2026-11-05-v2-d5-verify-r2.md) |
| 2026-11-05 | #79 (V2 D6) | `20261105T154916Z` | `pinned` | 0.76 | 0.32 | 12/15 | [V2 D6 retrieval guardrails](2026-11-05-v2-d6-retrieval-guardrails.md) |
| 2026-11-05 | #79 (V2 D6) | `20261105T154940Z` | `pinned` | 0.76 | 0.32 | 12/15 | [V2 D6 retrieval guardrails](2026-11-05-v2-d6-retrieval-guardrails.md) |
| 2026-11-06 | #79 (V2 D6) | `20261105T160001Z` | `pinned` | 0.76 | 0.30 | 12/14 | [V2 D6 r2](2026-11-06-v2-d6-retrieval-guardrails-r2.md) |
| 2026-11-06 | #79 (V2 D6) | `20261105T160032Z` | `pinned` | 0.76 | 0.30 | 12/14 | [V2 D6 r2](2026-11-06-v2-d6-retrieval-guardrails-r2.md) |
| 2026-11-06 | #82 (V2 D7) | `20261105T171800Z` | `pinned` | 0.76 | 0.30 | 13/14 | [V2 D7 tracing and injection](2026-11-06-v2-d7-observability.md) |
| 2026-11-06 | #82 routing | `comparison` | `routing` | n/a | n/a | n/a | [Model routing comparison](2026-11-06-v2-routing-comparison.md) |
| 2026-11-06 | #96 | `20261105T204517Z` | `pinned` (quota 2) | 0.78 | 0.29 | 14/14 | [Sub-query quota experiment](2026-11-06-v2-subquery-quota.md) |
| 2026-11-06 | #96 | `20261106T060233Z` | `pinned` | 0.76 | 0.30 | 13/14 | [Quota follow-up gate](2026-11-06-v2-quota-followup.md) |
| 2026-11-06 | #96 | `20261106T060737Z` | `pinned` | 0.76 | 0.30 | 13/14 | [Quota-aware baseline](2026-11-06-v2-quota-baseline.md) |
| 2026-11-06 | #96 | `20261106T060813Z` | `pinned` | 0.76 | 0.30 | 13/14 | [Quota-aware baseline gate](2026-11-06-v2-quota-baseline-gate.md) |
| 2026-11-06 | #96 | `20261106T060914Z` | `pinned` (quota 2) | 0.78 | 0.29 | 14/14 | [Sub-query quota r2](2026-11-06-v2-subquery-quota-r2.md) |
| 2026-11-06 | #96 | `20261106T100459Z` | `aggregation` | n/a | n/a | n/a | [Aggregation fixture baseline](2026-11-06-v2-aggregation-baseline.md) |
| 2026-11-06 | #96 | `20261106T104138Z` | `aggregation` (router) | n/a | n/a | n/a | [Router on the aggregation fixture](2026-11-06-v2-router-fixture.md) |
| 2026-11-06 | #96 | `20261106T105801Z` | `aggregation` (single-hop k=7) | n/a | n/a | n/a | [Single-hop k=7 comparison](2026-11-06-v2-multibook-baseline-k7.md) |
| 2026-11-06 | #96 | `20261106T105819Z` | `aggregation` (routed per-book k=7) | n/a | n/a | n/a | [Per-book retrieval prototype](2026-11-06-v2-multibook-retrieval.md) |
| 2026-11-06 | #106 | `20261106T121322Z` | `aggregation_holdout` (single-hop k=7) | n/a | n/a | n/a | [Held-out single-hop k=7](2026-11-06-v2-holdout-single-k7.md) |
| 2026-11-06 | #106 | `20261106T121335Z` | `aggregation_holdout` (routed per-book k=7) | n/a | n/a | n/a | [Held-out routed k=7](2026-11-06-v2-holdout-routed-k7.md) |
| 2026-11-06 | #105 | `20261106T110000Z` | `aggregation_holdout` (multi-book generation, k=15 / top-k 7) | n/a | n/a | 11/15 | [Multi-book generation](2026-11-06-105-multibook-generation.md) |
| 2026-11-07 | #118 | `20261106T203024Z` | `pinned` | 0.76 | 0.30 | 13/14 | [Lore answers gate](2026-11-07-118-lore-answers.md) |
| 2026-11-07 | #113 | `20261106T214850Z` | `pinned` | 0.76 | 0.31 | 13/15 | [Ingest re-baseline](2026-11-07-113-ingest-rebaseline.md) |
| 2026-11-07 | #113 | `20261106T214917Z` | `pinned` | 0.76 | 0.31 | 13/15 | [Ingest gate](2026-11-07-113-ingest-gate.md) |
| 2026-11-07 | #105 | `20261106T224550Z` | `aggregation` (retrieval diagnostic) | n/a | n/a | n/a | [Multi-book diagnostic](2026-11-07-105-multibook-diagnostic.md) |
| 2026-11-07 | #105 | `20261106T224853Z` | `aggregation` (k x selection ablation) | n/a | n/a | n/a | [Multi-book ablation](2026-11-07-105-multibook-ablation.md) |
| 2026-11-07 | #105 | `20261106T233126Z` | `aggregation_holdout` (multi-book k=3) | n/a | n/a | 11/15 | [Multi-book holdout k=3](2026-11-07-105-multibook-holdout-k3.md) |
| 2026-11-08 | #87 | `20261107T184204Z` | `pinned` | 0.76 | 0.31 | 13/15 | [Subject-pack gate](2026-11-08-87-subject-packs-gate.md) |
| 2026-11-08 | #97 | `20261108T080558Z` | `pinned` (persona off, reproduction) | 0.76 | 0.31 | 13/15 | [Persona eval wiring](2026-11-08-97-persona-eval-wiring.md) |
| 2026-11-08 | #97 | `20261108T080720Z` | `pinned-persona` | 0.76 | 0.29 | 12/14 | [Persona eval wiring](2026-11-08-97-persona-eval-wiring.md) |
| 2026-11-09 | #191 | `exam-20261109-c0d00cb0` | `dada-bank-exam` | n/a | n/a | n/a | [DADA bank eval](2026-11-09-191-dada-bank-eval.md) |
| 2026-11-10 | #213 | `exam-20261110-charms-1.0.0` | `charms-bank-exam` | n/a | n/a | n/a | [Charms bank eval](2026-11-10-213-charms-bank-eval.md) |
| 2026-11-10 | #213 pattern | `exam-20261110-potions-1.0.0` | `potions-bank-exam` | n/a | n/a | n/a | [Potions bank eval](2026-11-10-213-potions-bank-eval.md) |
| 2026-11-10 | #213 pattern | `exam-20261110-transfiguration-1.0.0` | `transfiguration-bank-exam` | n/a | n/a | n/a | [Transfiguration bank eval](2026-11-10-213-transfiguration-bank-eval.md) |
| 2026-11-10 | #213 pattern | `exam-20261110-herbology-1.0.0` | `herbology-bank-exam` | n/a | n/a | n/a | [Herbology bank eval](2026-11-10-213-herbology-bank-eval.md) |
| 2026-11-13 | #261 | `exam-20261113-5e5fb6bf` | `charms-bank-exam` | n/a | n/a | n/a | [Charms judge calibration](2026-11-13-261-charms-judge-calibration.md) |
| 2026-11-13 | #264 | `exam-20261113-82042d78` | `potions-bank-exam` | n/a | n/a | n/a | [Potions judge calibration](2026-11-13-264-potions-judge-calibration.md) |
| 2026-11-13 | #264 | `exam-20261113-787aeb63` | `potions-bank-exam` | n/a | n/a | n/a | [Potions judge calibration](2026-11-13-264-potions-judge-calibration.md) |
| 2026-11-13 | #266 | `exam-20261113-86c01740` | `transfiguration-bank-exam` | n/a | n/a | n/a | [Transfiguration judge calibration](2026-11-13-266-transfiguration-judge-calibration.md) |
| 2026-11-13 | #266 | `exam-20261113-6a67f74c` | `transfiguration-bank-exam` | n/a | n/a | n/a | [Transfiguration judge calibration](2026-11-13-266-transfiguration-judge-calibration.md) |
| 2026-11-13 | #266 | `exam-20261113-e9c20843` | `transfiguration-bank-exam` | n/a | n/a | n/a | [Transfiguration judge calibration](2026-11-13-266-transfiguration-judge-calibration.md) |
| 2026-11-13 | #266 | `exam-20261113-cd7353e3` | `transfiguration-bank-exam` | n/a | n/a | n/a | [Transfiguration judge calibration](2026-11-13-266-transfiguration-judge-calibration.md) |
| 2026-11-13 | #266 | `exam-20261113-cf3e7b00` | `transfiguration-bank-exam` | n/a | n/a | n/a | [Transfiguration judge calibration](2026-11-13-266-transfiguration-judge-calibration.md) |
| 2026-11-13 | #267 | `exam-20261113-605efece` | `herbology-bank-exam` | n/a | n/a | n/a | [Herbology judge calibration](2026-11-13-267-herbology-judge-calibration.md) |
| 2026-11-13 | #267 | `exam-20261113-c8ee76b7` | `herbology-bank-exam` | n/a | n/a | n/a | [Herbology judge calibration](2026-11-13-267-herbology-judge-calibration.md) |
| 2026-11-13 | #271 | `exam-20261113-dada-1.1.0` | `dada-bank-exam` | n/a | n/a | n/a | [DADA 1.1.0 bank eval](2026-11-13-271-dada-1.1.0.md) |
| 2026-11-13 | #273 | `exam-20261113-273-rebaseline-1` | `dada-bank-exam` | n/a | n/a | n/a | [DADA calibration re-baseline](2026-11-13-273-dada-calibration-rebaseline.md) |
| 2026-11-13 | #273 | `exam-20261113-273-rebaseline-2` | `dada-bank-exam` | n/a | n/a | n/a | [DADA calibration re-baseline](2026-11-13-273-dada-calibration-rebaseline.md) |
| 2026-11-13 | #273 | `exam-20261113-273-rebaseline-3` | `dada-bank-exam` | n/a | n/a | n/a | [DADA calibration re-baseline](2026-11-13-273-dada-calibration-rebaseline.md) |
| 2026-11-13 | #275 | `exam-20261113-dada-median3` | `dada-bank-exam` | n/a | n/a | n/a | [DADA median calibration](2026-11-13-275-dada-median-calibration.md) |
| 2026-11-13 | #277 | `exam-20261113-277-judge-probe` | `dada-bank-exam` | n/a | n/a | n/a | [DADA judge model probe](2026-11-13-277-dada-judge-model-probe.md) |
| 2026-11-14 | #279 | `exam-20261114-279-transfiguration-4-2-gated` | `transfiguration-bank-exam` | n/a | n/a | n/a | [Transfiguration mid-band calibration](2026-11-14-279-transfiguration-midband-calibration.md) |
| 2026-11-14 | #279 | `exam-20261114-279-herbology-4-2-gated` | `herbology-bank-exam` | n/a | n/a | n/a | [Herbology mid-band calibration](2026-11-14-279-herbology-midband-calibration.md) |
| 2026-11-14 | #279 | `exam-20261114-279-transfiguration-midband-diagnostic` | `transfiguration-bank-exam` | n/a | n/a | n/a | [Transfiguration mid-band calibration](2026-11-14-279-transfiguration-midband-calibration.md) |
| 2026-11-14 | #279 | `exam-20261114-279-herbology-midband-diagnostic` | `herbology-bank-exam` | n/a | n/a | n/a | [Herbology mid-band calibration](2026-11-14-279-herbology-midband-calibration.md) |
| 2026-11-14 | #281 | `exam-20261114-281-midband-prompt-probe` | `transfiguration-bank-exam`, `herbology-bank-exam` | n/a | n/a | n/a | [Mid-band prompt probe](2026-11-14-281-midband-prompt-probe.md) (in-memory, probe only) |
| 2026-11-09 | #176 | `20261109T171502Z`, `20261109T161750Z`, `20261109T161910Z`, `20261109T162635Z`, `20261109T162833Z`, `20261109T171430Z` | `persona-conformance` | n/a | n/a | n/a | [Persona lesson voice](2026-11-09-176-persona-lesson-voice.md) |
| 2026-11-10 | #176 | `20261109T174845Z` | `persona-conformance` | n/a | n/a | n/a | [Persona lesson voice r2](2026-11-10-176-persona-lesson-voice-r2.md) |
| 2026-11-12 | #248 | `20261112T135058Z`, `20261112T111751Z`, `20261112T113707Z`, `20261112T122937Z`, `20261112T125848Z`, `20261112T130542Z`, `20261112T133009Z`, `20261112T134656Z` | `rag-eval` | n/a | n/a | 2/30 | [Lesson and multi-turn RAG baseline](2026-11-12-248-rag-eval-foundation.md) |
| 2026-11-12 | #248 | `20261112T135138Z` | `rag-eval` (repro) | n/a | n/a | 2/30 | [Lesson and multi-turn RAG reproducibility](2026-11-12-248-rag-eval-repro.md) |
| 2026-11-13 | #249 | `20261112T172756Z` | `rag-eval` | n/a | n/a | 2/30 | [Context-aware retrieval](2026-11-13-249-context-aware-retrieval.md) |
| 2026-11-13 | #249 | `20261112T173800Z` | `rag-eval` (post-review) | n/a | n/a | 2/30 | [Context-aware retrieval r2](2026-11-13-249-context-aware-retrieval-r2.md) |
| 2026-11-13 | #258 | `20261113T033913Z` | `rag-calibration` (14-item first pass) | n/a | n/a | n/a | [Calibration first pass](2026-11-13-258-faithfulness-calibration-first-pass.md) |
| 2026-11-13 | #258 | `20261113T035711Z` | `rag-calibration` (18-item pre-fix pass) | n/a | n/a | n/a | [Calibration pre-fix pass](2026-11-13-258-faithfulness-calibration-prefix.md) |
| 2026-11-13 | #258 | `20261113T040759Z` | `rag-calibration` (final) | n/a | n/a | n/a | [Lesson faithfulness calibration](2026-11-13-258-faithfulness-calibration.md) |
| 2026-11-13 | #258 | `20261113T070629Z` | `rag-calibration` (owner-adopted) | n/a | n/a | n/a | [Lesson faithfulness calibration adopted](2026-11-13-258-faithfulness-calibration-adopted.md) |
| 2026-11-13 | #251 | `20261113T072932Z` | `rag-eval` (hard paragraph gate, rejected) | n/a | n/a | 5/30 | [Hard paragraph gate, rejected](2026-11-13-251-hard-paragraph-gate.md) |
| 2026-11-13 | #251 | `20261113T073645Z` | `rag-eval` | n/a | n/a | 4/30 | [Lesson grounding first slice](2026-11-13-251-lesson-faithfulness.md) |
| 2026-11-13 | #251 | `20261113T080422Z` | `rag-eval` (round-robin expansion, grounded-answer check) | n/a | n/a | 5/30 | [Lesson grounding first slice](2026-11-13-251-lesson-faithfulness.md) |
| 2026-11-13 | #251 | `20261113T081233Z` | `rag-eval` (best-draft fallback) | n/a | n/a | 5/30 | [Lesson grounding first slice](2026-11-13-251-lesson-faithfulness.md) |
| 2026-11-13 | #251 | `20261113T082146Z` | `rag-eval` (example id removed, rejected) | n/a | n/a | 3/30 | [Lesson grounding first slice](2026-11-13-251-lesson-faithfulness.md) |
| 2026-11-13 | #251 | `20261113T082310Z` | `rag-eval` (shipped) | n/a | n/a | 4/30 | [Lesson grounding first slice](2026-11-13-251-lesson-faithfulness.md) |
| 2026-11-13 | #251 | `20261113T082614Z` | `rag-eval` (baseline re-pin) | n/a | n/a | 4/30 | [Lesson grounding first slice](2026-11-13-251-lesson-faithfulness.md) |
| 2026-11-13 | #251 | `20261113T090915Z` | `rag-eval` (post-review verification) | n/a | n/a | 4/30 | [Lesson grounding first slice](2026-11-13-251-lesson-faithfulness.md) |
| 2026-11-22 | #310 | `20261122T120323Z` | `pinned` (hierarchy prepended) | 0.76 | 0.31 | 13/15 | [Instruction hierarchy order](2026-11-22-310-hierarchy-order.md) |
| 2026-11-22 | #310 | `20261122T122234Z` | `rag-eval` (hierarchy first, persona) | n/a | n/a | 11/30 | [Instruction hierarchy order](2026-11-22-310-hierarchy-order.md) |
| 2026-11-28 | #327 | `routing-20261128-327` | `routing-phrase-coverage` (deterministic, then Nova Micro `on`) | n/a | n/a | n/a | [Routing phrase coverage](2026-11-28-327-routing-phrase-coverage.md) |
| 2026-12-03 | #339 | `20261203T151142Z`, `20261203T151234Z`, `20261203T151531Z` | `rag-eval` (lexical veto removed; third run gated) | n/a | n/a | 8/30 | [Lexical teaching veto removal](2026-12-03-339-lexical-veto-removal.md) |
| 2026-12-04 | #340 | `20261203T221041Z`, `20261203T222611Z` | `pinned` + `rag-eval` (persona voice schema; answer/lesson prompts byte-identical) | 0.76 | 0.31 | 12/15 (corpus), 8/30 (lesson) | [Persona voice schema](2026-12-04-340-persona-voice-schema.md) |
| 2026-12-04 | #354 | `20261204T093515Z`, `20261204T094715Z` | `rag-eval` (four voice cards; lesson preamble) | n/a | n/a | 5/30 | [Differentiated professor voices](2026-12-04-354-professor-voices.md) |
| 2026-12-04 | #342 | `20261204T123845Z` (voice), `20261204T111254Z`, `20261204T111658Z`, `20261204T112429Z`, `20261204T112933Z`, `20261204T121616Z`, `20261204T121732Z`, `20261204T123524Z`, `20261204T123646Z` (earlier/conformance), `20261204T113640Z` (RAG) | `persona-voice` + `rag-eval` (voice suite; Potions and Transfiguration exception) | n/a | n/a | 7/30 (RAG) | [Professor voice conformance](2026-12-04-342-voice-conformance.md) |
| 2026-12-04 | #368 | `20261204T215621Z` (recorded), `20261204T210610Z`, `20261204T211319Z`, `20261204T212454Z` (pilots) | `persona-voice-spike` (control vs split frame, samples 3) | n/a | n/a | n/a | [Split-frame voice spike](2026-12-04-368-split-frame-voice-spike.md) |
| 2026-12-05 | #370 | `20261205T085051Z`, `20261205T081917Z`, `20261205T093006Z`, `20261205T101558Z`, `20261205T114657Z` (voice); `20261205T084058Z`, `20261205T083229Z`, `20261205T083613Z`, `20261205T091854Z`, `20261205T100522Z`, `20261205T113741Z`, `20261205T115552Z` (RAG) | `persona-voice` + `rag-eval` (v0 arms; superseded by the three-layer v4 record) | n/a | n/a | 6/30 (RAG) | [Production split frame](2026-12-05-370-split-frame-production.md) |
| 2026-12-05 | #370 | `20261205T135228Z` (voice), `20261205T134059Z` (RAG), `20261205T140804Z` (Arm D, rejected) | `persona-voice` + `rag-eval` (three-layer-v1, v4 frames; core shape exception) | n/a | n/a | 8/30 (RAG core) | [Three-layer contract](2026-12-05-370-three-layer-contract.md) |
| 2026-12-06 | #375 | `20261205T193428Z` (off), `20261205T193926Z`, `20261205T200424Z` (on; the latter pinned), `20261205T185939Z`, `20261205T192041Z`, `20261205T192529Z` (rejected DeepSeek arm), `20261205T191843Z` (all-turn cascade) | `rag-eval` (claim validator; Mistral claim judge; floor 0.30) | n/a | n/a | 12/30 (binary core), claim support 0.9856 | [Claim validator](2026-12-06-375-claim-validator.md) |
| 2026-12-06 | #373 | `20261205T204935Z`, `20261205T205346Z`, `20261205T210915Z` | `persona-voice` (45 scenarios, samples 3; feedback route) | n/a | n/a | core shape 1/45 | [Voice fixture](2026-12-06-373-voice-fixture.md) |
| 2026-12-06 | #381 | `20261205T214736Z`, `20261205T214812Z`, `20261205T215038Z`, `20261205T220418Z` | `rag-eval` (threaded validation, context draft; claim tail merge) | n/a | n/a | 12/30 (binary), claim 0.9952 | [Threaded verify](2026-12-06-381-threaded-verify.md) |

Exam-bank runs use `n/a` for the chat metrics; the deterministic, independent
and calibration tables are in the record. The explicit-mode gate (#353) is
deterministic and produces no run id, so its hash and gate live in
`eval/routing/test_explicit.py` and `scripts/measure_explicit_modes.py` rather
than in a row here; the #339 row is the RAG run that gates the explicit-lesson
change.

## Template

Copy this into the new file and replace every value. Keep the raw summary block
verbatim: it is the `render_run()` output, including its `wrote` lines, but not
the final `next: write a run record` reminder.

````markdown
# Run record: <ticket> <short name>

- Date: <YYYY-MM-DD>
- Run id: `<run_id from the CSV filename>`
- Ticket: #<n> (V2 D<n>)
- Config: `<config>` (<reranker on or off>)
- Artifacts: `eval/results/baseline.csv` (committed or unchanged), `eval/results/<run_id>.csv` (local, gitignored)

## Configuration

| Field | Value |
|---|---|
| Generator | `<model slug>` |
| Judge | `<model slug>` |
| Reranker | `<model>` or none, pool <n> |
| Embedder | `<provider>` / `<model>`, <n> dims |
| Chunking | size <n>, overlap <n>, min size <n> |
| Retrieval | hybrid (dense + BM25, RRF), `k = <n>`, `rrf_k = <n>`, candidates <n> |
| Sub-query quota | <n> per retrieval leg, or 0 for global fusion |
| Gold set | <n> items: <n> answerable, <n> unanswerable |
| Judged sample | <n>, round-robin across the answerable slices |

## Retrieval

| Slice | n | Hit@5 | Recall@5 | MRR |
|---|---|---|---|---|
| overall | | | | |
| simple | | | | |
| multi_part | | | | |
| named_reference | | | | |

## Abstention

| Slice | Refused | Rate |
|---|---|---|
| overall | | |
| near_miss_unanswerable | | |
| off_topic | | |

## Generation (judged sample)

| Slice | n | EM | F1 | Judge correct | Faithful |
|---|---|---|---|---|---|
| overall | | | | | |
| simple | | | | | |
| named_reference | | | | | |
| multi_part | | | | | |

Judge buckets: <n> correct, <n> partial, <n> wrong. Grounded <n>/<n>. <n> answers
in the sample abstained.

## Reading

- <What moved, by slice, and what did not.>
- <What this changes for the next ticket.>
- <Anything that makes the numbers unsafe to compare with a previous run.>

## Reproduce

```
uv run python scripts/run_eval.py
uv run python scripts/run_eval.py --check
```

Pin with `--write-baseline` only when replacing the baseline. A check immediately
after pinning compares the baseline to its own copied run and is refused.

## Raw summary

```text
<paste the summary printed at the end of the run>
```
````
