"""Minimal Amazon Bedrock Converse client over HTTPX, authenticated with a Bedrock API key (Bearer)."""
import hashlib
import json
import re
from typing import Optional
from urllib.parse import quote

import httpx
from pydantic import BaseModel

from siteguard.config import Settings
from siteguard.logging_config import get_logger

logger = get_logger()


class LLMError(Exception):
    """The model call failed. The message is safe to display."""


class LLMResult(BaseModel):
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cached: bool = False


def model_label(model_id: str) -> str:
    """Readable name, e.g. 'au.anthropic.claude-haiku-4-5-20251001-v1:0' -> 'Claude Haiku 4.5'."""
    name = model_id.split(".", 1)[-1] if model_id.split(".", 1)[0] in ("au", "apac", "global", "us", "eu") else model_id
    name = name.split(".", 1)[-1]  # drop the vendor prefix
    name = re.sub(r"-\d{8}.*$|-v\d.*$|:\d+$", "", name)
    words = name.replace("-", " ").split()
    out: list[str] = []
    for w in words:
        if out and w.isdigit() and out[-1].replace(".", "").isdigit():
            out[-1] = f"{out[-1]}.{w}"
        else:
            out.append(w if w.isdigit() else w.capitalize())
    return " ".join(out)


class BedrockClient:
    def __init__(self, settings: Settings, cache: Optional[dict[str, LLMResult]] = None,
                 model_id: Optional[str] = None) -> None:
        if not settings.llm_configured:
            raise LLMError("The LLM is not configured.")
        self.settings = settings
        self.cache = cache if cache is not None else {}
        self.model_id = model_id or settings.bedrock_model_id or ""

    def converse(self, system: str, prompt: str, max_tokens: Optional[int] = None, temperature: float = 0.2) -> LLMResult:
        key = hashlib.sha256(json.dumps([self.model_id, system, prompt, max_tokens, temperature]).encode()).hexdigest()
        if key in self.cache:
            return self.cache[key].model_copy(update={"cached": True})
        s = self.settings
        url = f"https://bedrock-runtime.{s.bedrock_region}.amazonaws.com/model/{quote(self.model_id, safe='')}/converse"
        body = {"system": [{"text": system}], "messages": [{"role": "user", "content": [{"text": prompt}]}],
                "inferenceConfig": {"maxTokens": max_tokens or s.llm_max_tokens, "temperature": temperature}}
        headers = {"Authorization": f"Bearer {s.aws_bearer_token_bedrock.get_secret_value()}",
                   "Content-Type": "application/json"}
        try:
            response = httpx.post(url, json=body, headers=headers, timeout=s.llm_timeout_seconds)
        except httpx.TimeoutException as exc:
            raise LLMError("The model did not respond in time.") from exc
        except httpx.HTTPError as exc:
            logger.warning("Bedrock request failed: %s", type(exc).__name__)
            raise LLMError("The model could not be reached.") from exc
        try:
            data = response.json()
        except json.JSONDecodeError as exc:
            raise LLMError(f"The model returned an unreadable response (HTTP {response.status_code}).") from exc
        if response.status_code != 200:
            message = str(data.get("message", ""))[:160] if isinstance(data, dict) else ""
            logger.warning("Bedrock HTTP %s: %s", response.status_code, message)
            raise LLMError(f"The model call failed (HTTP {response.status_code}). {message}")
        try:
            text = "".join(part.get("text", "") for part in data["output"]["message"]["content"]).strip()
        except (KeyError, TypeError) as exc:
            raise LLMError("The model response had an unexpected shape.") from exc
        usage = data.get("usage", {}) if isinstance(data, dict) else {}
        result = LLMResult(text=text, model=self.model_id, input_tokens=int(usage.get("inputTokens", 0)),
                           output_tokens=int(usage.get("outputTokens", 0)))
        self.cache[key] = result
        return result
