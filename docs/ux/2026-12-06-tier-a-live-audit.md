# Tier A live frontend audit

- Date: 2026-12-06
- Ticket: #385
- Status: protocol; audit not yet run
- Target: https://owl.monitus.org, https://api.monitus.org
- Browser: in-app Chromium, fresh profile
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
  out of scope.
- Not analytics or telemetry. Nothing is added to the app or the page.
- Not a feature change. A blocker gets a follow-up ticket; everything else is
  recorded.

## Claims

This audit supports: "tested live on production across four viewports with
console and network capture, including failure injection."

It does not support: "user-tested" or "usable by students". Those need Tier B.

## Method

1. Clear localStorage and cookies, then open the gate at 390x844.
2. For each viewport, run the flows A1-A9 in order and record the result.
3. Keep the console and network panels open. Record every error, unhandled
   rejection, 4xx/5xx and the stream timings.
4. Run the failure injection C1-C6 on a fresh page per case.
5. Run D1-D5 last, on the room that carries the longest answer.
6. Record each check as pass, fail or n/a. Every fail gets a severity and a
   one-line reproduction.

## Environment

| Field | Value |
|---|---|
| Date and time | |
| Browser and version | |
| Operating system | |
| Viewports | 390x844, 768x1024, 1366x768, 1920x1080 |
| Network | local broadband; slow 3G for C1 |
| Web | https://owl.monitus.org |
| API | https://api.monitus.org |
| Packs | DADA 1.1.0, the other four 1.0.0 |

## Test data

| Use | Value |
|---|---|
| Student name | Audit Student |
| Lesson question | What is a Boggart? |
| Practice request | Give me a practice question on the Disarming Charm. |
| Feedback answer | Expelliarmus disarms the opponent by forcing the wand out of their hand. |
| Refusal question | What will be on the exam? |
| Exam | DADA paper, 6 MCQ and 4 short answers |

## Checks

| Id | Check | Expected | Result |
|---|---|---|---|
| A1 | Gate accepts a valid name and rejects blank or digit-first names | inline error, no navigation | pending |
| A2 | Lesson question returns prose, citations and the grounding line | answer, sources, `Checked: ...` line | pending |
| A3 | Source panel opens, shows the material and source ref, and retries on failure | note opens; retry works | pending |
| A4 | Practice returns a question and marking points | question with a source | pending |
| A5 | Feedback accepts an answer and returns a provisional mark | mark, what is right, what is missing | pending |
| A6 | Policy refusal does not leak exam content | in-world refusal, no paper text | pending |
| A7 | Exam paper can be sat, submitted and found in history | paper, score, history row | pending |
| A8 | Subjects API 500 leaves the venue usable | room opens, Ask falls back | pending |
| A9 | 404 route renders the not-found page | no blank screen | pending |
| B1 | Console has no errors or unhandled rejections on any route | zero errors | pending |
| B2 | No failed requests or CORS errors on the happy path | zero failures | pending |
| B3 | First token and full answer time are recorded | numbers in the record | pending |
| C1 | Slow 3G keeps the streaming state visible and recoverable | no stuck spinner | pending |
| C2 | Reload mid-stream does not duplicate the turn | one answer after reload | pending |
| C3 | Back button mid-request does not leave a ghost request | no stale send | pending |
| C4 | Double-send is prevented or coalesced | one turn | pending |
| C5 | Clearing cookies mid-exam gives a clear error and a way back | explained failure | pending |
| C6 | 500 on the chat stream shows the error copy and a retry | error, retry | pending |
| D1 | Keyboard-only reaches the gate, tabs, send and source panel | focus order is usable | pending |
| D2 | Focus moves to the answer box and to errors where expected | visible focus | pending |
| D3 | 200% zoom and 390px keep actions visible and text unclipped | no overflow | pending |
| D4 | Reduced motion removes non-essential animation | no motion | pending |
| D5 | Long answer and long citation do not overflow at 390px | readable wrap | pending |

## Severity

| Level | Definition | Action |
|---|---|---|
| blocker | A first-time user cannot complete a core flow, or the page breaks | follow-up ticket before the preview claim |
| major | A core flow is confusing or recoverable only with knowledge of the app | record; fix if cheap |
| minor | Cosmetic or low-frequency | record as a known limitation |
| nit | Preference | record only |

## Findings

Pending. Each finding records the check id, severity, route, viewport,
reproduction, expected, actual, screenshot and follow-up.

## Result

Pending. The record is complete when every check has a result and every fail has
a severity and a reproduction.

## Follow-ups

Pending.
