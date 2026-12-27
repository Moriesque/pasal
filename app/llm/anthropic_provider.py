import json
import os

import anthropic

from .base import SCHEMA, SYSTEM_PROMPT, Draft, ProviderUnavailable


# NaraRouter ignores output_config.format, so the schema is also written in the prompt.
SYSTEM = f"{SYSTEM_PROMPT}\n\nReply with one JSON object only, no other text, matching this JSON schema:\n{json.dumps(SCHEMA)}"


def render(excerpts: list[dict]) -> str:
    return "\n\n".join(
        f"<excerpt id=\"{e['id']}\" regulation=\"{e['doc']}\" pasal=\"{e['pasal']}\">\n{e['text']}\n</excerpt>"
        for e in excerpts)


class AnthropicAnswerer:
    def __init__(self) -> None:
        # Reads AI_API_KEY from the environment.
        self.client = anthropic.Anthropic(api_key=os.getenv("AI_API_KEY"),
                                          base_url=os.getenv("AI_BASE_URL") or "https://router.bynara.id")
        self.model = os.getenv("AI_MODEL") or "claude-haiku-5.5"
        self.effort = os.getenv("AI_EFFORT") or "low"

    def answer(self, question: str, excerpts: list[dict]) -> Draft:
        try:
            r = self.client.messages.create(
                model=self.model,
                max_tokens=3000,
                system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
                output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
                messages=[{"role": "user", "content": f"{render(excerpts)}\n\n<question>{question}</question>"}],
            )
        except anthropic.RateLimitError as e:
            raise ProviderUnavailable("Layanan model sedang sibuk, coba lagi sebentar lagi") from e
        except anthropic.APIError as e:
            raise ProviderUnavailable("Layanan model sedang bermasalah") from e
        if r.stop_reason == "refusal":
            return Draft(False, [], "Pertanyaan ini tidak bisa diproses.", r.usage.input_tokens, r.usage.output_tokens)
        try:
            text = next(b.text for b in r.content if b.type == "text")
            data = json.loads(text[text.index("{"):text.rindex("}") + 1])  # some models add a ```json fence
            paragraphs = [{"text": p["text"], "cites": [int(c) for c in p["cites"]]} for p in data["paragraphs"]]
            return Draft(data["answerable"], paragraphs, data["note"], r.usage.input_tokens, r.usage.output_tokens)
        except (StopIteration, ValueError, KeyError, TypeError) as e:  # cut off, or a gateway that ignores the schema
            raise ProviderUnavailable("Jawaban model tidak terbaca, coba lagi") from e
