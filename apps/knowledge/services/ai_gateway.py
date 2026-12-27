"""Pluggable OpenAI-compatible AI Gateway (3 slots + Local-to-Cloud Auto-Fallback)."""
from __future__ import annotations

import base64
import hashlib
import logging
import math
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx
from django.conf import settings
from openai import APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI, OpenAI

try:
    from httpx2 import Timeout as OpenAITimeout
except ImportError:
    from httpx import Timeout as OpenAITimeout

logger = logging.getLogger(__name__)


@dataclass
class ChatResult:
    text: str
    provider_used: str  # local_primary | cloud_fallback | offline_extractive
    model: str


class AIGateway:
    """Unified OpenAI-compatible adapter supporting Local AI (llama.cpp/Ollama/vLLM) + Cloud API."""

    def __init__(self, config: dict | None = None) -> None:
        self.cfg = config if config is not None else getattr(settings, "AI_GATEWAY", {})
        self._health_cache: tuple[float, bool] | None = None

    @property
    def embedding_model(self) -> str:
        return self.cfg.get("EMBEDDING_MODEL", "gemini-embedding-001")

    @property
    def embedding_dimensions(self) -> int:
        return int(self.cfg.get("EMBEDDING_DIMENSIONS", 1024))

    @property
    def local_connect_timeout(self) -> float:
        return float(self.cfg.get("LOCAL_CONNECT_TIMEOUT", 3.0))

    def _timeout(self, is_local: bool):
        connect = self.local_connect_timeout if is_local else 10.0
        read = 120.0 if is_local else 60.0
        return OpenAITimeout(connect=connect, read=read, write=30.0, pool=5.0)

    def _has_primary_chat(self) -> bool:
        return bool(self.cfg.get("CHAT_PRIMARY_BASE_URL"))

    def _has_fallback_chat(self) -> bool:
        return bool(self.cfg.get("CHAT_FALLBACK_BASE_URL") and self.cfg.get("CHAT_FALLBACK_API_KEY"))

    def check_local_ai_online(self, *, force: bool = False) -> bool:
        if not self._has_primary_chat():
            return False
        now = time.monotonic()
        if not force and self._health_cache and (now - self._health_cache[0]) < 15.0:
            return self._health_cache[1]

        base = self.cfg["CHAT_PRIMARY_BASE_URL"].rstrip("/")
        url = f"{base}/models"
        online = False
        try:
            with httpx.Client(timeout=self.local_connect_timeout) as client:
                resp = client.get(url)
                online = resp.status_code < 500
        except Exception:
            online = False

        self._health_cache = (now, online)
        return online

    def get_status(self) -> dict[str, object]:
        local_online = self.check_local_ai_online()
        if local_online:
            active_model = self.cfg.get("CHAT_PRIMARY_MODEL", "local-llm")
        elif self._has_fallback_chat():
            active_model = self.cfg.get("CHAT_FALLBACK_MODEL", "gemini-2.5-flash")
        else:
            active_model = "โหมดค้นเอกสารตรง"

        return {
            "local_ai_online": local_online,
            "active_chat_model": active_model,
            "embedding_model": self.embedding_model,
            "embedding_dimensions": self.embedding_dimensions,
        }

    def _make_sync_client(self, base_url: str, api_key: str, *, is_local: bool) -> OpenAI:
        return OpenAI(
            base_url=base_url,
            api_key=api_key or "local-no-key",
            timeout=self._timeout(is_local=is_local),
            max_retries=0 if is_local else 1,
        )

    def _make_async_client(self, base_url: str, api_key: str, *, is_local: bool) -> AsyncOpenAI:
        return AsyncOpenAI(
            base_url=base_url,
            api_key=api_key or "local-no-key",
            timeout=self._timeout(is_local=is_local),
            max_retries=0 if is_local else 1,
        )

    def _local_chat_kwargs(self) -> dict[str, object]:
        kwargs: dict[str, object] = {
            "max_tokens": int(self.cfg.get("CHAT_MAX_TOKENS", 512)),
        }
        if self.cfg.get("CHAT_PRIMARY_DISABLE_THINKING", True):
            kwargs["reasoning_effort"] = "none"
        return kwargs

    def chat_complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        slot: str = "chat",
    ) -> ChatResult:
        """Synchronous completion with Local Primary -> Cloud Fallback."""
        if slot == "digest":
            base_url = self.cfg.get("DIGEST_BASE_URL", "")
            api_key = self.cfg.get("DIGEST_API_KEY", "")
            model = self.cfg.get("DIGEST_MODEL", "gemini-2.5-flash")
            if base_url and api_key:
                is_local = "127.0.0.1" in base_url or "localhost" in base_url or "192.168." in base_url
                client = self._make_sync_client(base_url, api_key, is_local=is_local)
                extra = self._local_chat_kwargs() if is_local else {}
                resp = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    **extra,
                )
                return ChatResult(
                    text=(resp.choices[0].message.content or "").strip(),
                    provider_used="digest_llm",
                    model=model,
                )
            return ChatResult(text="", provider_used="offline_extractive", model="rule-based")

        # Slot 1: CHAT_LLM (Local Primary -> Cloud Fallback)
        if self._has_primary_chat():
            model = self.cfg.get("CHAT_PRIMARY_MODEL", "Qwen3.6-35B")
            try:
                client = self._make_sync_client(
                    self.cfg["CHAT_PRIMARY_BASE_URL"],
                    self.cfg.get("CHAT_PRIMARY_API_KEY", "local-no-key"),
                    is_local=True,
                )
                resp = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    **self._local_chat_kwargs(),
                )
                return ChatResult(
                    text=(resp.choices[0].message.content or "").strip(),
                    provider_used="local_primary",
                    model=model,
                )
            except (APIConnectionError, APITimeoutError, APIStatusError, httpx.HTTPError, OSError) as exc:
                logger.warning("Local AI primary unavailable (%s); falling back to Cloud API.", exc)

        if self._has_fallback_chat():
            model = self.cfg.get("CHAT_FALLBACK_MODEL", "gemini-2.5-flash")
            client = self._make_sync_client(
                self.cfg["CHAT_FALLBACK_BASE_URL"],
                self.cfg["CHAT_FALLBACK_API_KEY"],
                is_local=False,
            )
            resp = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
            )
            return ChatResult(
                text=(resp.choices[0].message.content or "").strip(),
                provider_used="cloud_fallback",
                model=model,
            )

        return ChatResult(text="", provider_used="offline_extractive", model="extractive")

    async def stream_chat_complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
    ) -> AsyncIterator[tuple[str, str]]:
        """Async generator yielding (event_type, value) with Local -> Cloud auto-fallback."""
        if self._has_primary_chat():
            model = self.cfg.get("CHAT_PRIMARY_MODEL", "Qwen3.6-35B")
            try:
                client = self._make_async_client(
                    self.cfg["CHAT_PRIMARY_BASE_URL"],
                    self.cfg.get("CHAT_PRIMARY_API_KEY", "local-no-key"),
                    is_local=True,
                )
                stream = await client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    stream=True,
                    **self._local_chat_kwargs(),
                )
                yield ("meta", f"local_primary:{model}")
                async for chunk in stream:
                    delta = chunk.choices[0].delta.content if chunk.choices else None
                    if delta:
                        yield ("token", delta)
                return
            except (APIConnectionError, APITimeoutError, APIStatusError, httpx.HTTPError, OSError) as exc:
                logger.warning("Local AI stream failed (%s); falling back to Cloud API.", exc)

        if self._has_fallback_chat():
            model = self.cfg.get("CHAT_FALLBACK_MODEL", "gemini-2.5-flash")
            client = self._make_async_client(
                self.cfg["CHAT_FALLBACK_BASE_URL"],
                self.cfg["CHAT_FALLBACK_API_KEY"],
                is_local=False,
            )
            stream = await client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                stream=True,
            )
            yield ("meta", f"cloud_fallback:{model}")
            async for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yield ("token", delta)
            return

        yield ("meta", "offline_extractive:local")

    def describe_image(self, image_bytes: bytes, mime_type: str = "image/png") -> str | None:
        """Use Vision-capable DIGEST_LLM to transcribe/describe scanned PDFs or images."""
        base_url = self.cfg.get("DIGEST_BASE_URL", "")
        api_key = self.cfg.get("DIGEST_API_KEY", "")
        model = self.cfg.get("DIGEST_MODEL", "gemini-2.5-flash")
        if not (base_url and api_key):
            return None

        b64 = base64.b64encode(image_bytes).decode("ascii")
        client = self._make_sync_client(base_url, api_key, is_local=False)
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "ถอดข้อความทั้งหมดจากภาพนี้เป็นภาษาไทย/อังกฤษตามต้นฉบับ และสรุปตารางเป็น Markdown อย่างกระชับ",
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                        },
                    ],
                }
            ],
            temperature=0.1,
        )
        return (resp.choices[0].message.content or "").strip() or None

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate 1024-dim embeddings via configured provider, or deterministic local fallback."""
        if not texts:
            return []

        base_url = self.cfg.get("EMBEDDING_BASE_URL", "")
        api_key = self.cfg.get("EMBEDDING_API_KEY", "")
        model = self.embedding_model
        dims = self.embedding_dimensions

        if base_url and api_key:
            try:
                is_local = "127.0.0.1" in base_url or "localhost" in base_url or "192.168." in base_url
                client = self._make_sync_client(base_url, api_key, is_local=is_local)
                kwargs: dict[str, object] = {"model": model, "input": texts}
                if not is_local:
                    kwargs["dimensions"] = dims
                resp = client.embeddings.create(**kwargs)
                return [item.embedding for item in resp.data]
            except Exception as exc:
                logger.warning("Embedding API unavailable (%s); using local hashed fallback vector.", exc)

        return [deterministic_hash_embedding(t, dims=dims) for t in texts]


def deterministic_hash_embedding(text: str, dims: int = 1024) -> list[float]:
    """Deterministic lightweight char-trigram vector for offline dev/test without API keys."""
    vec = [0.0] * dims
    normalized = " ".join((text or "").lower().split())
    if not normalized:
        return vec

    grams = [normalized[i : i + 3] for i in range(max(len(normalized) - 2, 1))]
    for gram in grams:
        digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "big") % dims
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def get_ai_gateway() -> AIGateway:
    return AIGateway()
