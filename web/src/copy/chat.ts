import type { ChatMode, LessonScope, RequestMode } from "../api/chat";
import type { PersonaState, Subject } from "../data/subjects";
import { sharedCopy } from "./shared";

// Student-facing room copy. The professor's scripted replies live in the
// persona cards. This module owns only the shared chrome: it composes the
// per-subject `room` lines from ../data/subjects.ts with the shared contract
// sentences. The card and the room block never own the same line.

const MODE_LABELS: Record<ChatMode, string> = {
  answer: "Answer",
  practice: "Practice",
  feedback: "Feedback",
  meta: "Office note",
  personal: "Office note",
  lesson: "Lesson",
  fact: "Office note",
  clarify: "Office note",
  policy: "Office note",
  abstain: "Office note",
};

// The server emits meta, personal, fact, policy and abstain only when
// OWL_PERSONA is on. The badge reads "Professor" when the venue's API-derived
// persona state is live; the static subject value is only the fallback when
// /v1/subjects is unreachable.
export function modeLabel(
  mode: ChatMode,
  personaState: PersonaState,
): string {
  if (
    (mode === "meta" ||
      mode === "personal" ||
      mode === "fact" ||
      mode === "policy" ||
      mode === "abstain") &&
    personaState === "live"
  ) {
    return "Professor";
  }
  return MODE_LABELS[mode];
}

export function chatGreeting(
  subject: Subject,
  lesson: boolean,
  lessonFallback: boolean,
  vacant: boolean,
): string {
  if (vacant) {
    return `Welcome to the ${subject.name} revision room. Answers come from the department's notes, and nothing beyond them is guessed. No professor has been appointed to this department yet.`;
  }
  // With the live persona off, the room keeps neutral copy and never claims
  // the professor wrote the welcome. With it on, the subject's own room line
  // sets the register and the shared sentences keep the contract.
  if (subject.personaState !== "live") {
    if (lesson) {
      const outside = lessonFallback
        ? "If a question falls outside them, I will answer from the reference books and tell you when I have done so."
        : "If a question falls outside the notes, I will say so rather than guess.";
      return `Welcome to the ${subject.name} revision room. I can answer from the department's notes. ${outside}`;
    }
    return "Welcome to the revision room. Ask the professor about the reference books. Every answer will show the passages it rests on, and nothing beyond them is guessed.";
  }
  if (lesson) {
    const outside = lessonFallback
      ? "If a question falls outside them, I will answer from the reference books and tell you when I have done so."
      : "If a question falls outside the notes, I will say so rather than guess.";
    return `${subject.room.greeting} I teach from the department's own notes; ask about the set topics, or use Practice when you want a question. ${outside}`;
  }
  return `${subject.room.greeting} Ask ${subject.professor} about the reference books, or use Practice when you want a question.`;
}

export function scopeNote(scope: LessonScope): string | null {
  if (scope === "in_pack") {
    return "I have drawn this from the department's notes. The passages below show where it comes from; they are a guide to the sources, not a check of every sentence.";
  }
  if (scope === "mixed") {
    return "I have drawn part of this from the department's notes and part from the reference books. The passages below show where it comes from; they are a guide to the sources, not a check of every sentence.";
  }
  if (scope === "off_pack") {
    return "From the reference books";
  }
  return null;
}

export function abstainNote(
  subject: Subject,
  requestMode: RequestMode | undefined,
  lesson: boolean,
  lessonFallback: boolean,
): string {
  if (subject.personaState === "live") {
    // The sent request selects the source, not the response scope: an answer
    // inside the lesson grace window used the reference books, and practice or
    // feedback can abstain for lack of material rather than absence.
    const fromNotes =
      requestMode === undefined ? lesson : requestMode === "lesson";
    let source: string;
    if (fromNotes) {
      source = lessonFallback
        ? "I could not ground it in the department's notes or the reference books."
        : "I could not ground it in the department's notes.";
    } else if (requestMode === "answer" || requestMode === undefined) {
      source = "I could not ground it in the reference books.";
    } else {
      source = "I could not ground it in the sources for this room.";
    }
    return `${subject.room.abstain} ${source}`;
  }
  if (lesson) {
    return lessonFallback
      ? "The department's notes and the reference books could not confirm this, and nothing is guessed."
      : "The department's notes could not confirm this, and nothing is guessed.";
  }
  return "The reference books could not confirm this, and nothing is guessed.";
}

export const chatCopy = {
  modes: {
    ask: "Ask",
    practice: "Practice",
    feedback: "Feedback",
  },
  modeTablist: "Study mode",
  placeholder: {
    preparing: "Preparing the room…",
    vacant: "Ask about the reference books…",
    ready: "Ask the professor…",
    practice: "Ask for a practice question…",
    feedbackQuestion: "The question you answered…",
    feedbackAnswer: "Write your answer…",
  },
  ask: "Ask",
  practise: "Practise",
  feedback: "Get feedback",
  markAnswer: "Mark my answer",
  thinking: "Thinking…",
  retry: sharedCopy.retry,
} as const;
