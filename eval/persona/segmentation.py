"""Segment a generated answer into the reviewed frame and the teaching core.

The implementation lives in `app.pipeline.generate.segment` because the lesson
validator and the eval must use one split. This module keeps the eval's public
import path stable for the persona and RAG harnesses.
"""

from __future__ import annotations

from app.pipeline.generate.segment import SegmentedAnswer, segment_answer

__all__ = ["SegmentedAnswer", "segment_answer"]
