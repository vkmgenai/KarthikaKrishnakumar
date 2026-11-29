"""RAGAS structured-output transport backed by authenticated Codex CLI."""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Type

from ragas.llms import InstructorBaseRagasLLM

from aegistrade.llm_backend import CodexClient


@dataclass
class CodexRagasLLM(InstructorBaseRagasLLM):
    """Run RAGAS-owned prompts through AegisTrade's tool-free Codex adapter.

    RAGAS 0.4 collection metrics supply both the prompt and the Pydantic
    response model. The adapter binds that model as an explicit JSON contract
    and validates the CLI response before returning it to RAGAS.
    """

    model: str = "codex-default"
    max_tokens: int = 4096

    def _generate(self, prompt: str, response_model: Type[Any]) -> Any:
        schema = response_model.model_json_schema()
        bound_prompt = (
            f"{prompt}\n\n"
            "Return only one JSON object satisfying this response schema. "
            "Do not add markdown, commentary, or fields outside the schema.\n"
            f"RESPONSE_SCHEMA={json.dumps(schema, ensure_ascii=True, separators=(',', ':'))}"
        )
        client = CodexClient(
            model=self.model,
            max_calls=1,
            max_output_tokens_total=self.max_tokens,
        )
        text = client.complete(bound_prompt, max_tokens=self.max_tokens)
        return response_model.model_validate_json(text)

    def generate(self, prompt: str, response_model: Type[Any]) -> Any:
        return self._generate(prompt, response_model)

    async def agenerate(self, prompt: str, response_model: Type[Any]) -> Any:
        return await asyncio.to_thread(self._generate, prompt, response_model)
