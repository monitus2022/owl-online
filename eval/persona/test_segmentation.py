"""Tests for the three-layer answer segmentation (#370)."""

from __future__ import annotations

from eval.persona.segmentation import segment_answer

OPENER = "Measure first, and write down what you measured."
CLOSER = "What did you measure, and why that amount?"


def test_verbatim_frame_is_removed_and_the_core_is_kept() -> None:
    answer = f"{OPENER}\n\nA bezoar is an antidote [mat:x].\n\n{CLOSER}"
    result = segment_answer(answer, opener=OPENER, closer=CLOSER)
    assert result.opener_found
    assert result.closer_found
    assert result.frame_found
    assert result.core == "A bezoar is an antidote [mat:x]."


def test_a_missing_opener_still_removes_the_closer() -> None:
    answer = f"A bezoar is an antidote [mat:x].\n\n{CLOSER}"
    result = segment_answer(answer, opener=OPENER, closer=CLOSER)
    assert not result.opener_found
    assert result.closer_found
    assert result.core == "A bezoar is an antidote [mat:x]."


def test_a_paraphrased_frame_stays_in_the_core() -> None:
    # The safe direction: if the model paraphrased the opener, it is judged.
    answer = "Always measure. A bezoar is an antidote [mat:x]."
    result = segment_answer(answer, opener=OPENER, closer=CLOSER)
    assert not result.frame_found
    assert result.core == answer


def test_the_closer_is_removed_from_its_last_occurrence() -> None:
    answer = f"{OPENER}\n\n{CLOSER}\n\nA core sentence.\n\n{CLOSER}"
    result = segment_answer(answer, opener=OPENER, closer=CLOSER)
    assert result.core.startswith(CLOSER)
    assert result.core.endswith("A core sentence.")
    assert result.core.count(CLOSER) == 1


def test_whitespace_is_collapsed_but_paragraphs_are_kept() -> None:
    answer = f"  {OPENER}  \n\n\n\nFirst paragraph.   \n\nSecond paragraph.\n\n  {CLOSER}  "
    result = segment_answer(answer, opener=OPENER, closer=CLOSER)
    assert result.core == "First paragraph.\n\nSecond paragraph."


def test_a_closer_that_does_not_end_the_answer_is_not_removed() -> None:
    answer = f"{OPENER}\n\n{CLOSER}\n\nA core sentence."
    result = segment_answer(answer, opener=OPENER, closer=CLOSER)
    assert result.opener_found
    assert not result.closer_found
    assert result.core.startswith(CLOSER)
    assert result.core.endswith("A core sentence.")


def test_an_empty_frame_is_a_no_op() -> None:
    result = segment_answer("Core only.", opener="", closer="")
    assert result.core == "Core only."
    assert not result.frame_found
