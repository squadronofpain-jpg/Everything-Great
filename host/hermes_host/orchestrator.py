import os
from typing import Dict, List, Optional

import httpx

from .config import DEFAULT_MODEL, LM_STUDIO_URL, OLLAMA_URL


class ModelOrchestrator:
    """Routes prompts to local (LM Studio / Ollama) or cloud OpenAI-compatible providers."""

    def __init__(self) -> None:
        self.default_model = DEFAULT_MODEL

    def resolve_provider(self, model: Optional[str] = None) -> Dict[str, str]:
        chosen = (model or self.default_model).strip()
        if chosen.startswith("ollama/"):
            return {"base_url": OLLAMA_URL, "model": chosen.split("/", 1)[1], "api_key": "ollama"}
        if chosen.startswith("openai/") and os.environ.get("OPENAI_API_KEY"):
            return {
                "base_url": "https://api.openai.com/v1",
                "model": chosen.split("/", 1)[1],
                "api_key": os.environ["OPENAI_API_KEY"],
            }
        return {"base_url": LM_STUDIO_URL, "model": chosen, "api_key": "lm-studio"}

    async def complete(self, messages: List[Dict[str, str]], model: Optional[str] = None) -> str:
        route = self.resolve_provider(model)
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{route['base_url']}/chat/completions",
                headers={"Authorization": f"Bearer {route['api_key']}"},
                json={"model": route["model"], "messages": messages, "temperature": 0.2},
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
