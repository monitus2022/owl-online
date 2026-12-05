"""Split a generated answer into the reviewed frame and the teaching core.

The three-layer contract (#370) treats the persona opener and closer as a
reviewed voice layer and judges the core for correctness and teaching shape.
The frame lines are known exactly, so the split is deterministic: remove the
reviewed opener and closer if they appear, and judge what remains. A frame line
the model paraphrased or dropped stays in the core and is judged, which fails in
the safe direction.

The lesson validator (#375) uses the same split, so it edits only the core and
never rewrites a reviewed frame line.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_BLANK_LINES = re.compile(r"\n{3,}")
_SPACES = re.compile(r"[ \t]+")


@dataclass(frozen=True)
class SegmentedAnswer:
    opener: str
    closer: str
    core: str
    opener_found: bool
    closer_found: bool

    @property
    def frame_found(self) -> bool:
        return self.opener_found or self.closer_found


def clean_text(text: str) -> str:
    """Collapse whitespace inside lines and at most one blank line between them."""
    text = "\n".join(line.rstrip() for line in text.splitlines())
    text = _SPACES.sub(" ", text)
    text = _BLANK_LINES.sub("\n\n", text)
    return text.strip()


def segment_answer(answer: str, *, opener: str, closer: str) -> SegmentedAnswer:
    """Remove the reviewed opener and closer, and return the core.

    The opener is removed from its first occurrence. The closer is removed only
    when it ends the answer, because the reviewed closer is the final line; a
    core sentence that happens to match it elsewhere is left in place.
    """
    text = answer
    opener_found = False
    closer_found = False
    if opener:
        index = text.find(opener)
        if index >= 0:
            text = text[:index] + text[index + len(opener):]
            opener_found = True
    if closer:
        # The closer is the last line. Only strip it when it actually ends the
        # answer, so a core sentence that happens to match is not cut.
        end = text.rstrip()
        if end.endswith(closer):
            text = end[: -len(closer)] + text[len(end):]
            closer_found = True
    return SegmentedAnswer(
        opener=opener,
        closer=closer,
        core=clean_text(text),
        opener_found=opener_found,
        closer_found=closer_found,
    )


__all__ = ["SegmentedAnswer", "clean_text", "segment_answer"]
