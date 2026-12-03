"""Text normalisation for artwork copy.

Dieline proofs frequently letter-space display type ("T o t a l") and split
words across spans. We keep two views: a readable one for regexes and a
space-free one for detecting markers that survive any spacing.
"""

from __future__ import annotations

import re


def normalize_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    # Collapse single-letter runs: "T o t a l" -> "Total".
    text = re.sub(r"(?<=\b\w) (?=\w\b)", "", text)
    return text.strip()


def compact_text(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()
