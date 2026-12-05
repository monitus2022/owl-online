"""The public scoring contract version (#370).

Whole-answer runs up to `20261205T115552Z` are `three-layer-v0`: the judges saw
one undifferentiated answer. From the three-layer contract on, the reviewed
persona opener and closer are excluded from the correctness and teaching-shape
judges, and the whole-answer scores are kept as reported guards.
"""

SCORE_CONTRACT = "three-layer-v1"
