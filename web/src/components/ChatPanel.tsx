import { useEffect, useRef, useState } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import { askStream, ChatError } from "../api/chat";
import type {
  ChatMode,
  EvidenceReport,
  LessonScope,
  RequestMode,
} from "../api/chat";
import {
  abstainNote,
  chatCopy,
  chatGreeting,
  modeLabel,
  scopeNote,
} from "../copy";
import { practiceStartersFor, startersFor } from "../data/subjects";
import type { StudyMode, Subject } from "../data/subjects";
import { stripCitationMarkers } from "../data/sources";
import { useStudentName } from "../data/student";
import { EvidenceInspector } from "./EvidenceInspector";
import { Silhouette } from "./Silhouette";
import { SourcePanel } from "./SourcePanel";

// Chat. Every affordance addresses the professor; the greeting, abstention
// note and status copy follow the department's personaState. Each venue keeps
// one anonymous thread in sessionStorage, so the API can resolve a follow-up
// against earlier turns; requests without a thread stay stateless. Model
// output is rendered as plain text only — never HTML — per the project rule.

interface Message {
  id: number;
  role: "student" | "professor";
  text: string;
  mode?: ChatMode;
  citations?: string[];
  typedCitations?: string[];
  materials?: string[];
  scope?: LessonScope;
  verifyStatus?: "checked" | "unverified" | "unchecked";
  verifyFactual?: number;
  verifySupported?: number;
  verifyDropped?: number;
  abstained?: boolean;
  failed?: boolean;
  needsInput?: boolean;
  retry?: string;
  // The explicit request that produced this turn, kept for a faithful retry.
  sentMode?: RequestMode;
  sentAnswer?: string;
  evidence?: EvidenceReport;
}

const THREAD_ID = /^[A-Za-z0-9_-]{8,64}$/;

const MODE_TABS: { id: StudyMode; label: string }[] = [
  { id: "ask", label: chatCopy.modes.ask },
  { id: "practice", label: chatCopy.modes.practice },
  { id: "feedback", label: chatCopy.modes.feedback },
];

function requestModeFor(mode: StudyMode, lesson: boolean): RequestMode {
  if (mode === "ask") return lesson ? "lesson" : "answer";
  return mode === "practice" ? "practice" : "feedback";
}

// A practice reply is free text with one or two questions and marking points.
// Feedback starts from the first question, not the marking points, so the
// answer under review is not handed over with the question.
function practiceQuestion(text: string): string {
  const clean = stripCitationMarkers(text).trim();
  const match = clean.match(/(?:^|\n)\s*([^?\n]*\?)/);
  // Fail closed: a reply without a question mark may be marking points, so do
  // not copy the whole reply into the Feedback question.
  return (match?.[1] ?? "").trim().slice(0, 1000);
}

function readThread(key: string): string | null {
  try {
    const existing = window.sessionStorage.getItem(key);
    return existing && THREAD_ID.test(existing) ? existing : null;
  } catch {
    return null;
  }
}

function writeThread(key: string, id: string): void {
  try {
    window.sessionStorage.setItem(key, id);
  } catch {
    // A blocked or full store still leaves the in-memory id usable.
  }
}

function newThreadId(): string {
  return typeof crypto.randomUUID === "function"
    ? crypto.randomUUID()
    : `thread-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function ChatPanel({
  subject,
  lesson,
  lessonFallback,
  ready,
}: {
  subject: Subject;
  lesson: boolean;
  lessonFallback: boolean;
  ready: boolean;
}) {
  const vacant = subject.professor === "Professor not yet appointed";
  const studentName = useStudentName();
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 0,
      role: "professor",
      text: "",
    },
  ]);
  const [mode, setMode] = useState<StudyMode>("ask");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [focusAnswer, setFocusAnswer] = useState(false);
  const [busy, setBusy] = useState(false);
  const answerRef = useRef<HTMLTextAreaElement>(null);
  const nextId = useRef(1);

  // "Mark my answer" and a needs_input reply both move the cursor to the
  // answer box. The mode switch, the message update and the busy flag land in
  // different renders, so focus only once the textarea exists and is enabled.
  useEffect(() => {
    if (mode !== "feedback") {
      if (focusAnswer) setFocusAnswer(false);
      return;
    }
    if (!focusAnswer) return;
    const box = answerRef.current;
    if (box && !box.disabled) {
      box.focus();
      setFocusAnswer(false);
    }
  }, [mode, focusAnswer, busy]);
  const [threadId] = useState(() => {
    // One anonymous thread per venue in this tab. A reload keeps it in
    // sessionStorage; closing the tab starts a new thread.
    const key = `owl-thread-${subject.apiSubject}`;
    const id = readThread(key) ?? newThreadId();
    writeThread(key, id);
    return id;
  });

  function updateProfessor(id: number, patch: (draft: Message) => Message) {
    setMessages((current) =>
      current.map((message) => (message.id === id ? patch(message) : message)),
    );
  }

  async function send(
    raw: string,
    retryId?: number,
    retryMode?: RequestMode,
    retryAnswer?: string,
  ) {
    const text = raw.trim();
    if (text === "" || busy || !ready) return;
    const requestMode = retryMode ?? requestModeFor(mode, lesson);
    const studentAnswer =
      requestMode === "feedback" ? (retryAnswer ?? answer.trim()) : undefined;
    setQuestion("");
    if (requestMode === "feedback") setAnswer("");
    setBusy(true);

    let professorId: number;
    if (retryId !== undefined) {
      // Reuse the failed turn so the transcript shows one question and the
      // answer streams back into the same bubble. A request that already
      // reached the server may still appear once more in thread memory; this
      // is a UI retry, not an idempotent request.
      professorId = retryId;
      updateProfessor(professorId, () => ({
        id: professorId,
        role: "professor",
        text: "",
        retry: text,
        sentMode: requestMode,
        sentAnswer: studentAnswer,
      }));
    } else {
      const studentId = nextId.current++;
      professorId = nextId.current++;
      setMessages((current) => [
        ...current,
        { id: studentId, role: "student", text },
        {
          id: professorId,
          role: "professor",
          text: "",
          retry: text,
          sentMode: requestMode,
          sentAnswer: studentAnswer,
        },
      ]);
    }

    let sawFinal = false;
    let sawError = false;
    try {
      for await (const streamEvent of askStream(
        text,
        subject.apiSubject,
        requestMode,
        threadId,
        studentName,
        studentAnswer,
      )) {
        if (streamEvent.name === "mode") {
          const data = streamEvent.data as { mode: ChatMode };
          updateProfessor(professorId, (draft) => ({ ...draft, mode: data.mode }));
        } else if (streamEvent.name === "token") {
          const data = streamEvent.data as { text: string };
          updateProfessor(professorId, (draft) => ({
            ...draft,
            text: draft.text + data.text,
          }));
        } else if (streamEvent.name === "reset") {
          updateProfessor(professorId, (draft) => ({ ...draft, text: "" }));
        } else if (streamEvent.name === "final") {
          sawFinal = true;
          const data = streamEvent.data as {
            answer: string;
            citations?: string[];
            lore_citations?: string[];
            material_citations?: string[];
            typed_citations?: string[];
            scope?: LessonScope | null;
            verify_status?: "checked" | "unverified" | "unchecked" | null;
            verify_factual?: number;
            verify_supported?: number;
            verify_dropped?: number;
            abstained: boolean;
            needs_input?: boolean;
            mode?: ChatMode;
            evidence?: EvidenceReport | null;
          };
          const chips = [
            ...(data.citations ?? []),
            ...(data.lore_citations ?? []).map((id) => `lore:${id}`),
          ];
          const answerText = typeof data.answer === "string" ? data.answer : "";
          const empty = answerText.trim() === "";
          updateProfessor(professorId, (draft) => ({
            ...draft,
            text: empty
              ? data.abstained
                ? ""
                : "The Academy returned an empty answer. Please ask again."
              : answerText,
            materials: data.material_citations ?? [],
            citations: chips,
            typedCitations: data.typed_citations ?? [],
            scope: data.scope ?? undefined,
            verifyStatus: data.verify_status ?? undefined,
            verifyFactual: data.verify_factual ?? 0,
            verifySupported: data.verify_supported ?? 0,
            verifyDropped: data.verify_dropped ?? 0,
            abstained: data.abstained,
            needsInput: data.needs_input ?? false,
            mode: data.mode ?? draft.mode,
            failed: empty && !data.abstained,
            evidence: import.meta.env.DEV
              ? (data.evidence ?? undefined)
              : undefined,
          }));
          if (data.needs_input) {
            // Keep the question so the student can answer without retyping.
            setQuestion(text);
            setFocusAnswer(true);
          }
        } else if (streamEvent.name === "error" && !sawFinal) {
          sawError = true;
          const data = streamEvent.data as { detail?: unknown };
          const detail =
            typeof data.detail === "string"
              ? data.detail
              : "The professor's answer failed. Please try again.";
          updateProfessor(professorId, (draft) => ({
            ...draft,
            text: detail,
            failed: true,
          }));
        }
      }
      if (!sawFinal && !sawError) {
        // A clean close without a final event is a failed turn, not a finished
        // one: the placeholder must not survive the stream.
        updateProfessor(professorId, (draft) => ({
          ...draft,
          text:
            draft.text === ""
              ? "The Academy closed the answer early. Please ask again."
              : `${draft.text}\nThe Academy closed the answer early. Please ask again.`,
          failed: true,
        }));
      }
    } catch (error) {
      // A late read error after the final event does not invalidate a complete
      // answer, and a handled error event is already on screen.
      if (sawFinal || sawError) return;
      const detail =
        error instanceof ChatError
          ? error.message
          : "The connection to the Academy was lost mid-answer.";
      updateProfessor(professorId, (draft) => ({
        ...draft,
        text: draft.text === "" ? detail : `${draft.text}\n${detail}`,
        failed: true,
        retry:
          error instanceof ChatError && !error.retryable
            ? undefined
            : draft.retry,
      }));
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    await send(question);
  }

  // WAI-ARIA tabs: arrow keys move activation around the three modes, Home/End
  // jump to the ends. The transcript is shared, so the panel does not remount
  // and the thread survives every switch.
  function moveModeTab(event: KeyboardEvent<HTMLDivElement>) {
    const index = MODE_TABS.findIndex((entry) => entry.id === mode);
    let next: StudyMode | null = null;
    if (event.key === "ArrowRight") {
      next = MODE_TABS[(index + 1) % MODE_TABS.length].id;
    } else if (event.key === "ArrowLeft") {
      next = MODE_TABS[(index + MODE_TABS.length - 1) % MODE_TABS.length].id;
    } else if (event.key === "Home") {
      next = MODE_TABS[0].id;
    } else if (event.key === "End") {
      next = MODE_TABS[MODE_TABS.length - 1].id;
    }
    if (next === null) return;
    event.preventDefault();
    setMode(next);
    document.getElementById(`mode-tab-${next}`)?.focus();
  }

  function markMyAnswer(message: Message) {
    setQuestion(practiceQuestion(message.text));
    setAnswer("");
    setMode("feedback");
    setFocusAnswer(true);
  }

  const starters =
    mode === "ask"
      ? startersFor(subject)
      : mode === "practice"
        ? practiceStartersFor(subject)
        : [];
  const placeholder = !ready
    ? chatCopy.placeholder.preparing
    : mode === "practice"
      ? chatCopy.placeholder.practice
      : mode === "feedback"
        ? chatCopy.placeholder.feedbackQuestion
        : vacant
          ? chatCopy.placeholder.vacant
          : subject.personaState === "live"
            ? subject.room.placeholder
            : chatCopy.placeholder.ready;
  // Only the latest professor turn may announce needs_input. When the student
  // answers, the next professor turn clears the region so a repeat request can
  // announce the same line again.
  const lastProfessor = [...messages]
    .reverse()
    .find((message) => message.role === "professor");
  const needsInput = lastProfessor?.needsInput ? lastProfessor : undefined;

  return (
    <section
      className="chat"
      aria-label={vacant ? "Chat with the department" : "Chat with the professor"}
    >
      <div className="visually-hidden" aria-live="polite">
        {needsInput ? stripCitationMarkers(needsInput.text) : ""}
      </div>
      <div
        className="tabs mode-tabs"
        role="tablist"
        aria-label={chatCopy.modeTablist}
        onKeyDown={moveModeTab}
      >
        {MODE_TABS.map((entry) => (
          <button
            key={entry.id}
            id={`mode-tab-${entry.id}`}
            role="tab"
            aria-selected={mode === entry.id}
            aria-controls="mode-panel"
            tabIndex={mode === entry.id ? 0 : -1}
            className={mode === entry.id ? "tab tab-on" : "tab"}
            onClick={() => setMode(entry.id)}
          >
            {entry.label}
          </button>
        ))}
      </div>
      <div
        id="mode-panel"
        className="chat-panel"
        role="tabpanel"
        aria-labelledby={`mode-tab-${mode}`}
      >
        <ol className="chat-log">
          {messages.map((message, index) => {
            const thinking =
              busy && index === messages.length - 1 && message.role === "professor";
            // The first turn is the room greeting: derive it at render time so
            // the API's persona/lesson flags, which arrive after mount, are
            // reflected without rewriting transcript state.
            const bodyText =
              message.id === 0
                ? chatGreeting(subject, lesson, lessonFallback, vacant)
                : message.text;
            const modeIsLesson =
              message.mode === "lesson" ||
              (message.mode === "abstain" && message.scope === "abstained");
            const scope = message.scope ? scopeNote(message.scope) : null;
            // The model still emits its inline citation brackets; the verified
            // ids live in the payload and the Sources row, so the prose drops
            // the machine markers. Student text is never rewritten.
            const displayText =
              message.role === "professor"
                ? stripCitationMarkers(bodyText)
                : bodyText;
            const body = (
              <>
                {message.role === "professor" && message.mode && (
                  <span className="mode-badge">{modeLabel(message.mode, subject.personaState)}</span>
                )}
                {modeIsLesson && scope && (
                  <p className="scope-note">{scope}</p>
                )}
                <p
                  className={message.failed ? "chat-text chat-failed" : "chat-text"}
                  role={message.failed ? "alert" : undefined}
                >
                  {displayText ||
                    (message.role === "professor"
                      ? message.abstained
                        ? ""
                        : "…"
                      : "")}
                </p>
                {message.failed &&
                  message.retry &&
                  index === messages.length - 1 && (
                    <button
                      type="button"
                      className="btn-quiet chat-retry"
                      onClick={() =>
                        void send(
                          message.retry ?? "",
                          message.id,
                          message.sentMode,
                          message.sentAnswer,
                        )
                      }
                      disabled={busy || !ready}
                      aria-label={`${chatCopy.retry}: ${
                        message.retry.length > 60
                          ? `${message.retry.slice(0, 60)}…`
                          : message.retry
                      }`}
                    >
                      {chatCopy.retry}
                    </button>
                  )}
                {message.role === "professor" &&
                  message.mode === "practice" &&
                  practiceQuestion(message.text) !== "" &&
                  index === messages.length - 1 &&
                  !message.failed &&
                  !message.abstained && (
                    <button
                      type="button"
                      className="btn-quiet chat-mark"
                      onClick={() => markMyAnswer(message)}
                      disabled={busy || !ready}
                    >
                      {chatCopy.markAnswer}
                    </button>
                  )}
                {message.role === "professor" && (
                  <SourcePanel
                    subject={subject.apiSubject}
                    materials={message.materials}
                    citations={message.citations}
                    typedCitations={message.typedCitations}
                    verifyStatus={message.verifyStatus}
                    verifyFactual={message.verifyFactual}
                    verifySupported={message.verifySupported}
                    verifyDropped={message.verifyDropped}
                  />
                )}
                {import.meta.env.DEV && message.evidence && (
                  <EvidenceInspector evidence={message.evidence} />
                )}
                {message.abstained && (
                  <p className="abstain-note">
                    {abstainNote(
                      subject,
                      message.sentMode,
                      modeIsLesson,
                      lessonFallback,
                    )}
                  </p>
                )}
              </>
            );
            return (
              <li key={message.id} className={`chat-turn chat-${message.role}`}>
                {message.role === "professor" ? (
                  <div className="professor-line">
                    <Silhouette
                      variant={subject.professorVariant}
                      thinking={thinking}
                    />
                    <div className="turn-body">{body}</div>
                  </div>
                ) : (
                  body
                )}
              </li>
            );
          })}
        </ol>
        {messages.length === 1 && !vacant && starters.length > 0 && (
          <div className="starter-chips" role="group" aria-label="Example questions">
            {starters.map((prompt) => (
              <button
                key={prompt}
                type="button"
                className="starter-chip"
                disabled={busy || !ready}
                onClick={() => void send(prompt)}
              >
                {prompt}
              </button>
            ))}
          </div>
        )}
        <form
          className={mode === "feedback" ? "chat-form chat-form-feedback" : "chat-form"}
          onSubmit={submit}
        >
          <label className="visually-hidden" htmlFor="chat-question">
            {mode === "feedback" ? "Practice question" : "Your question"}
          </label>
          <input
            id="chat-question"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder={placeholder}
            maxLength={1000}
            autoComplete="off"
            disabled={busy || !ready}
          />
          {mode === "feedback" && (
            <>
              <label className="visually-hidden" htmlFor="feedback-answer">
                Your answer
              </label>
              <textarea
                id="feedback-answer"
                ref={answerRef}
                value={answer}
                onChange={(event) => setAnswer(event.target.value)}
                placeholder={chatCopy.placeholder.feedbackAnswer}
                maxLength={6000}
                disabled={busy || !ready}
              />
            </>
          )}
          <button
            type="submit"
            disabled={busy || !ready || question.trim() === ""}
          >
            {busy
              ? chatCopy.thinking
              : mode === "ask"
                ? chatCopy.ask
                : mode === "practice"
                  ? chatCopy.practise
                  : chatCopy.feedback}
          </button>
        </form>
      </div>
    </section>
  );
}
