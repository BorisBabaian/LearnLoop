"""Deterministic source-only quote choices, before generation; no semantic ranking.

Every nonblank line and its sentence-like fragments are eligible. Original text is
never changed. These are provenance-safe options, not explanations inferred by code.
The LLM still chooses the quotation and the score; the shared validator still runs.
"""
import re

from learnloop.providers.base import ProviderError

CATALOG_VERSION = 'lines_and_sentences_v1'
MAX_CHOICES = 256
MAX_BYTES = 131072


def quote_candidates(text: str) -> list[str]:
    choices = []
    seen = set()
    size = 0

    def add(fragment):
        nonlocal size
        # Trimming boundary whitespace selects a smaller exact source substring;
        # internal whitespace, spelling, emoji, quote marks and case are untouched.
        fragment = fragment.strip()
        if not fragment or fragment in seen:
            return
        size += len(fragment.encode('utf-8'))
        if len(choices) >= MAX_CHOICES or size > MAX_BYTES:
            raise ProviderError('evidence_catalog_too_large')
        seen.add(fragment)
        choices.append(fragment)

    for line in text.splitlines():
        for fragment in re.split(r'(?<=[.!?])\s+', line):
            add(fragment)
        add(line)
    if not choices:
        raise ProviderError('evidence_catalog_empty')
    return choices
