"""LLM_PROVIDER wins when set; otherwise ANTHROPIC_API_KEY decides. Without a key Pasal still searches
and shows the matching articles; with a key it also writes a cited answer."""
import os
from functools import cache

from .base import Answerer, Draft, ProviderUnavailable


def provider_name() -> str:
    return os.getenv("LLM_PROVIDER") or ("anthropic" if os.getenv("ANTHROPIC_API_KEY") else "none")


def mode() -> str:
    return "answer" if provider_name() != "none" else "search"


@cache
def get_answerer() -> Answerer | None:
    name = provider_name()
    if name == "anthropic":
        from .anthropic_provider import AnthropicAnswerer
        return AnthropicAnswerer()
    if name == "none":
        return None
    raise ProviderUnavailable(f"LLM_PROVIDER tidak dikenal: {name}")


def verify(draft: Draft, allowed: set[int]) -> Draft:
    """Keep only citations to excerpts we actually sent; a paragraph left with none is dropped.
    An answer that keeps no paragraph is treated as not answerable."""
    kept, dropped = [], []
    for p in draft.paragraphs:
        cites = [c for c in p.get("cites", []) if c in allowed]
        dropped += [c for c in p.get("cites", []) if c not in allowed]
        if cites and p.get("text", "").strip():
            kept.append({"text": p["text"].strip(), "cites": cites})
    answerable = draft.answerable and bool(kept)
    note = draft.note if answerable or draft.note else "Pasal yang ditemukan tidak menjawab pertanyaan ini."
    return Draft(answerable, kept if answerable else [], note, draft.input_tokens, draft.output_tokens, dropped)


__all__ = ["Answerer", "Draft", "ProviderUnavailable", "get_answerer", "mode", "provider_name", "verify"]
