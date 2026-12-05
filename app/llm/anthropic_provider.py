import json
import os

import anthropic

from .base import SCHEMA, SYSTEM_PROMPT, Draft, ProviderUnavailable


def render(excerpts: list[dict]) -> str:
    return "\n\n".join(
        f"<excerpt id=\"{e['id']}\" regulation=\"{e['doc']}\" pasal=\"{e['pasal']}\">\n{e['text']}\n</excerpt>"
        for e in excerpts)


class AnthropicAnswerer:
    def __init__(self) -> None:
        # Reads ANTHROPIC_API_KEY from the environment.
        self.client = anthropic.Anthropic()
        self.model = os.getenv("LLM_MODEL", "claude-opus-5-5")
        self.effort = os.getenv("LLM_EFFORT", "low")

    def answer(self, question: str, excerpts: list[dict]) -> Draft:
        try:
            r = self.client.beta.messages.create(
                model=self.model,
                max_tokens=3000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
                output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
                messages=[{"role": "user", "content": f"{render(excerpts)}\n\n<question>{question}</question>"}],
            )
        except anthropic.RateLimitError as e:
            raise ProviderUnavailable("Layanan model sedang sibuk, coba lagi sebentar lagi") from e
        except anthropic.APIError as e:
            raise ProviderUnavailable("Layanan model sedang bermasalah") from e
        if r.stop_reason == "refusal":
            return Draft(False, [], "Pertanyaan ini tidak bisa diproses.", r.usage.input_tokens, r.usage.output_tokens)
        data = json.loads(next(b.text for b in r.content if b.type == "text"))
        return Draft(data["answerable"], data["paragraphs"], data["note"], r.usage.input_tokens, r.usage.output_tokens)
