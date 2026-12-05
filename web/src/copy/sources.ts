import { sharedCopy } from "./shared";

// Student-facing source labels. The exact book and chunk ids stay visible in
// the technical reference panel; this file owns the words around them.

export const sourceCopy = {
  rowLabel: "Passages",
  noteTitle: (label: string | null): string =>
    label !== null ? `From the department's notes: ${label}` : "From the department's notes",
  loading: "Fetching the note…",
  failed: "The note could not be opened.",
  meta: (topic: string): string => `${topic} · from the department's notes`,
  refsPrefix: "References:",
  details: "Exact references",
  loaded: "Note loaded.",
  verifyChecked: (
    supported: number,
    factual: number,
    dropped: number,
  ): string =>
    factual === 0
      ? "Grounded: no factual sentences needed checking."
      : dropped > 0
        ? `Grounded: ${supported} of ${factual} factual sentences supported; ${dropped} unsupported removed.`
        : `Grounded: ${supported} of ${factual} factual sentences supported by the cited notes.`,
  verifyUnverified:
    "Unverified: the grounding check was unavailable for this answer.",
  verifyUnchecked:
    "Not checked: this lesson was served without the grounding check.",
  verifyMethod:
    "Checked by a pinned judge against the cited notes; not a guarantee.",
  retry: sharedCopy.retry,
} as const;
