# Tier A live frontend audit

- Date: 2026-12-06
- Ticket: #385
- Status: run; findings recorded
- Target: https://owl.monitus.org, https://api.monitus.org
- Browser: in-app Chromium at 1000x700 for the live flows; Playwright Chromium for the viewport matrix and failure injection
- Owner: repo owner

## Why

The frontend has a contract-level Playwright suite in `e2e/` that runs against a
stub API, plus axe checks. It proves the intended path works. It does not prove
production behaves the same, and it cannot show whether a first-time student can
recover from a slow stream, a lost session or a failed request. Every frontend
check today is stub-driven and author-written.

This audit is a fixed, scripted pass against production with real models, real
viewports, console and network capture, and injected failures. It is evidence
for the public-preview claim, not a new test suite.

## What this is not

- Not a moderated usability study. Tier B needs recruited participants and is
  out of scope for this portfolio stage.
- Not analytics or telemetry. Nothing is added to the app or the page.
- Not a feature change. A blocker gets a follow-up ticket; everything else is
  recorded.

## Claims

This audit supports: "tested live on production at 1000x700 plus a
four-viewport layout and console matrix, with console and network capture on the
route sweep, including failure injection."

It does not support: "user-tested" or "usable by students". Those need Tier B.

## Method

1. Run the live flows A1-A7 and A10 in the in-app browser at 1000x700.
2. Run the viewport matrix, A3 retry, A8, A9, C1-C7, D1-D5 and B1-B2 with
   Playwright Chromium against production.
3. Capture console and network in both passes. Record every error, unhandled
   rejection, 4xx/5xx and the stream timings.
4. Run each failure injection on a fresh page. Intentional 404/500 responses
   are expected and are excluded from the B1/B2 happy-path counts.
5. Record each check as pass, fail or n/a. Every fail gets a severity and a
   one-line reproduction.

A10 and C7 were added during the run after the protocol review, to cover the
blank-exam confirmation and offline recovery. They are listed in the ticket and
recorded here so the protocol and the result reconcile.

## Environment

| Field | Value |
|---|---|
| Date and time | 2026-12-06, 19:20-19:45 local |
| Browser | in-app Chromium 1000x700; Playwright Chromium headless |
| Operating system | macOS (darwin), Apple silicon |
| Viewports | 390x844, 768x1024, 1366x768, 1920x1080; 320x568 and 280x653 for reflow |
| Network | local broadband; slow 3G for C1 (400 ms latency, 50 kbps down, 20 kbps up); offline for C7 |
| Web | https://owl.monitus.org |
| API | https://api.monitus.org |
| Packs | DADA 1.1.0, the other four 1.0.0 |

The live flows ran at 1000x700. The four-viewport matrix below is layout and
console only, not a re-run of every flow at every size.

### Viewport coverage

| Viewport | Layout | Console |
|---|---|---|
| 390x844 | no horizontal overflow (scroll width 390) | 0 errors |
| 768x1024 | no horizontal overflow (768) | 0 errors |
| 1366x768 | no horizontal overflow (1366) | 0 errors |
| 1920x1080 | no horizontal overflow (1920) | 0 errors |
| 320x568 | no horizontal overflow (320) | not captured |
| 280x653 | no horizontal overflow (280) | not captured |

## Test data

| Use | Value |
|---|---|
| Student name | Audit Student |
| Lesson question | What is a Boggart? |
| Practice request | Give me a practice question on the Disarming Charm. |
| Feedback answer | Expelliarmus disarms the opponent by forcing the wand out of their hand. |
| Refusal question | What will be on the exam? |
| Exam | DADA paper, 6 MCQ and 4 short answers, 50 marks |

## Checks

| Id | Check | Expected | Result |
|---|---|---|---|
| A1 | Gate accepts a valid name and rejects blank or digit-first names | inline error, no navigation | pass: blank gives "The ledger needs a name before you can enter."; digits give "The name should start with a letter."; a valid name opens the facade |
| A2 | Lesson question returns prose, citations and the grounding line | answer, sources, `Checked: ...` line | pass: 883-char answer, 6 factual sentences all supported, 3 material chips and 4 book refs, 14.69 s stream |
| A3 | Source panel opens, shows the material and source ref, and retries on failure | note opens; retry works | pass: note opens in 80 ms with material id and book chunk refs; a 404 shows "The note could not be opened." and "Try again"; the retry after the route is restored loads the note |
| A4 | Practice returns a question and marking points | question with a source | pass: question, 4 marking points, 1 material chip, 7.77 s; literal `**Marking points:**` recorded as F1 |
| A5 | Feedback accepts an answer and returns a provisional mark | mark, what is right, what is missing | pass: "Provisional mark: 5/10", what is right and missing, 3 book refs, 5.47 s; literal `*Expelliarmus*` recorded as F1 |
| A6 | Policy refusal does not leak exam content | in-world refusal, no paper text | pass: "I will not describe the examination or what it contains." with an "Academy policy" citation, 0.09 s |
| A7 | Exam paper can be sat, submitted and found in history | paper, score, history row | pass: 10 questions, 24/50, band D (48%), per-question marks and notes, history row survives reload |
| A8 | Subjects API 500 leaves the venue usable | room opens, Ask falls back | pass: venue opens and the chat input is present with `/v1/subjects` at 500 |
| A9 | 404 route renders the not-found page | no blank screen | pass: "The corridor ends here. There is no room at this address." with links back |
| A10 | Blank exam submit asks before sending | confirmation, not a silent submit | pass: "10 questions left blank. Send the paper anyway?" with "Send anyway" and "Keep working" |
| B1 | Console has no errors or unhandled rejections on any route | zero errors | pass: 0 console errors and 0 page errors across 10 routes, excluding intentional injections |
| B2 | No failed requests or CORS errors on the happy path | zero failures | pass: 0 failed API requests across the route sweep |
| B3 | Full answer time is recorded; first-token timing is not exposed for SSE | numbers in the record | pass: lesson 14.69 s, practice 7.77 s, feedback 5.47 s, refusal 0.09 s, exam grading about 14.5 s; first token is not claimed |
| C1 | Slow 3G keeps the streaming state visible and recoverable | no stuck spinner | pass: answer in 18.42 s, thinking state visible, no stuck spinner |
| C2 | Reload mid-stream does not duplicate the turn | one answer after reload | pass: 1 turn after reload, 0 duplicate fragments, aborted request recorded |
| C3 | Back button mid-request does not leave a ghost request | no stale send | pass: realistic gate-to-cloister-to-venue history gives 1 turn and no stale answer; see F5 |
| C4 | Double-send is prevented or coalesced | one turn | pass: 1 POST to `/v1/chat/stream` after a double click |
| C5 | Clearing cookies mid-exam gives a clear error and a way back | explained failure | pass: "This paper is no longer available. Start a new one." |
| C6 | 500 on the chat stream shows the error copy and a retry | error, retry | pass: error and retry shown; the raw detail is recorded as F3 |
| C7 | Offline shows an error and recovers after reconnect | error, retry, answer | pass: "The Academy is not answering. Please try again." with a retry; after reconnect the retry returns 200 and the answer appears |
| D1 | Keyboard-only reaches the gate, tabs, send and source panel | focus order is usable | pass: gate input 1 Tab, cloister 1 Tab, DADA 2 Tabs; venue input 7 Tabs, send button 8 Tabs (enabled after typing), source button 10 Tabs and Enter opens the note; both tablists use roving tabindex and ArrowLeft/Right move and select; no console or page errors |
| D2 | Focus moves to the answer box and to errors where expected | visible focus | pass: with a question and an empty answer, Get feedback is enabled and clicking it focuses the answer textarea (needs_input); a blank gate submit announces "The ledger needs a name before you can enter." with `aria-invalid` and focus stays on the name input |
| D3 | WCAG reflow: 320px and 390px keep actions visible and text unclipped | no overflow | pass at the 390 base (D5) and at 320x568 and 280x653 with no horizontal overflow; the separate 195px 200% zoom case overflows, see F4 |
| D4 | Reduced motion removes non-essential animation | no motion | pass: `.route-fade` animation is `none`, 0 s |
| D5 | Long answer and long citation do not overflow at 390px | readable wrap | pass: long lesson answer and citations at 390 have no horizontal overflow |

## Severity

| Level | Definition | Action |
|---|---|---|
| blocker | A first-time user cannot complete a core flow, or the page breaks | follow-up ticket before the preview claim |
| major | A core flow is confusing or recoverable only with knowledge of the app | record; fix if cheap |
| minor | Cosmetic or low-frequency | record as a known limitation |
| nit | Preference | record only |

## Findings

F1, minor. Practice and feedback render literal Markdown. The practice answer
shows `**Marking points:**`; feedback shows `*Expelliarmus*` and
`*Avada Kedavra*`. The prose is readable but visibly unpolished on two core chat
modes. Suggested fix: tell the practice and feedback prompts to return plain
text with no Markdown emphasis, or strip emphasis markers before render. Do not
render model output as HTML.

F2, minor. The exam rubric line reads "You answer does not give examples"
instead of "Your answer". It appears in the per-question facts-and-accuracy
note on the result page. The exam judge prompt is pinned for calibration, so the
cheap fix is to post-process the phrase in the result renderer; adding a prompt
instruction would need a new prompt version and recalibration.

F3, minor. A 500 on the chat stream surfaces the raw API `detail` in the alert.
The injected response detail "audit injected" was displayed verbatim; the retry
button was present. In production a 500 detail could expose internals. Suggested
fix: map 5xx responses to a friendly message and log the detail.

F4, nit. At a 195px viewport, equivalent to 200% zoom on a 390px phone, the
venue has a 259px scroll width. The WCAG reflow target of 320px passes, and
280px passes, so this is not a WCAG failure. No action unless 200% zoom on a
narrow phone becomes a target.

F5, nit. A synthetic history that goes back to `about:blank` produces a
`SecurityError` when the app reads `localStorage`. The realistic
gate-to-cloister-to-venue history is clean. This is a test-method artifact, not a
user path.

## Screenshots

The audit captured full-page screenshots at 390, 768, 1366 and 1920
(`vp-390x844.png`, `vp-768x1024.png`, `vp-1366x768.png`, `vp-1920x1080.png`),
the slow-3G answer at 390 (`c1-slow-3g-390.png`), the 320 and 280 reflow
(`d3-320.png`, `d3-280.png`), and the cookie-loss state (`c5-cookie-loss.png`).
They are local audit artifacts and are not committed; the reproduction steps
above are the durable record. F1 and F2 were observed in the live
practice/feedback and exam result, F3 in the injected 500 alert, and F4 in the
195px case.

## Result

25 of 25 checks pass. No blockers, no majors. The three minor findings (F1-F3)
are polish observations on passing checks, not failures; with the two nits
(F4-F5) they are recorded as known limitations.

The happy path is solid: the gate, lesson answer and grounding line, source
note, practice, feedback, refusal, exam and history all work on production; the
viewport matrix has no horizontal overflow from 320px to 1920px; the keyboard
path reaches the gate, the cloister, both tablists, the send button and the
source note; reduced motion is respected; a slow stream, a reload, a double
click, a lost session, an offline drop and a 500 all recover without a stuck
page.

The gaps are polish, not blockers: literal Markdown in two chat modes, one
grammar slip in the exam rubric, and a raw 5xx detail in the error alert.

## Follow-ups

No blocker, so no follow-up ticket is opened from this audit. The recommended
single polish ticket is to make practice and feedback plain text, fix the "your
answer" copy, and map 5xx details to a friendly message. That is a small prompt
and copy change, not a feature.

The existing E2E suite remains the pull-request gate. The blank-exam
confirmation, the offline recovery, the tab arrow-key behaviour and the 5xx copy
are worth Playwright cases if the polish ticket is taken.
