"""
maḥṣūl — Centralized Gemini Multi-Key Credential Manager & Usage Optimizer
Supports GEMINI_API_KEY_1, GEMINI_API_KEY_2, GEMINI_API_KEY_3, and GEMINI_API_KEY.
Never exposes raw API keys in logs or responses.
"""
from __future__ import annotations

import hashlib
import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

from app.config import settings

logger = logging.getLogger(__name__)

GEMINI_USER_RATE_LIMIT = 20
GEMINI_USER_WINDOW_SEC = 60.0
GEMINI_CACHE_TTL_SEC = 120.0
DEFAULT_COOLDOWN_SEC = 60.0


@dataclass
class KeyState:
    label: str
    secret: str
    status: str = "healthy"  # healthy | cooldown | invalid
    cooldown_until: float = 0.0
    last_error: str = ""


class GeminiCredentialManager:
    """Thread-safe Gemini key manager with backoff, shared-quota cooldown, and caching."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._keys: list[KeyState] = []
        self._loaded_signature: tuple[str, ...] = ()
        self._project_cooldown_until: float = 0.0
        self._user_timestamps: dict[str, list[float]] = {}
        self._response_cache: dict[str, tuple[float, str]] = {}
        self._farm_versions: dict[str, int] = {}
        self._inflight: dict[str, threading.Event] = {}
        self._clients: dict[str, Any] = {}

    def _sync_keys_from_settings(self) -> None:
        raw = [
            ("key_1", (settings.gemini_api_key_1 or "").strip()),
            ("key_2", (settings.gemini_api_key_2 or "").strip()),
            ("key_3", (settings.gemini_api_key_3 or "").strip()),
            ("key_default", (settings.gemini_api_key or "").strip()),
        ]
        seen: set[str] = set()
        candidates: list[tuple[str, str]] = []
        for label, val in raw:
            if val and val not in seen:
                seen.add(val)
                candidates.append((label, val))

        sig = tuple(v for _, v in candidates)
        if sig != self._loaded_signature:
            self._keys = [KeyState(label=lbl, secret=val) for lbl, val in candidates]
            self._loaded_signature = sig
            self._project_cooldown_until = 0.0

    def has_configured_keys(self) -> bool:
        with self._lock:
            self._sync_keys_from_settings()
            return len(self._keys) > 0

    def get_health_summary(self) -> dict:
        """Safe diagnostics without exposing any key values."""
        now = time.monotonic()
        with self._lock:
            self._sync_keys_from_settings()
            return {
                "configured_count": len(self._keys),
                "project_cooldown_active": now < self._project_cooldown_until,
                "keys": [
                    {
                        "label": k.label,
                        "status": (
                            "healthy"
                            if k.status == "cooldown" and now >= k.cooldown_until
                            else k.status
                        ),
                    }
                    for k in self._keys
                ],
            }

    def check_user_rate_limit(self, user_id: str) -> bool:
        """Returns True if allowed, False if per-user Gemini limit exceeded."""
        now = time.monotonic()
        with self._lock:
            stamps = [
                t for t in self._user_timestamps.get(user_id, [])
                if now - t < GEMINI_USER_WINDOW_SEC
            ]
            if len(stamps) >= GEMINI_USER_RATE_LIMIT:
                self._user_timestamps[user_id] = stamps
                return False
            stamps.append(now)
            self._user_timestamps[user_id] = stamps
            return True

    def invalidate_farm_cache(self, farm_id: Optional[str]) -> None:
        """Invalidate cached AgriCopilot responses when farm observations change."""
        if not farm_id:
            return
        with self._lock:
            self._farm_versions[farm_id] = self._farm_versions.get(farm_id, 0) + 1
            prefix = f"{farm_id}|"
            for k in [key for key in self._response_cache if f"|{prefix}" in key]:
                self._response_cache.pop(k, None)

    def _build_cache_key(
        self, user_id: str, farm_id: Optional[str], language: str, query: str
    ) -> str:
        with self._lock:
            ver = self._farm_versions.get(farm_id or "global", 0)
        q_hash = hashlib.sha256(query.strip().lower().encode("utf-8")).hexdigest()[:16]
        return f"{user_id}|{farm_id or 'global'}|{ver}|{language}|{q_hash}"

    def _get_healthy_key(self) -> Optional[KeyState]:
        now = time.monotonic()
        with self._lock:
            self._sync_keys_from_settings()
            if now < self._project_cooldown_until:
                return None
            for k in self._keys:
                if k.status == "invalid":
                    continue
                if k.status == "cooldown" and now < k.cooldown_until:
                    continue
                if k.status == "cooldown":
                    k.status = "healthy"
                    k.cooldown_until = 0.0
                return k
            return None

    def _mark_key_error(self, key_state: KeyState, exc: Exception) -> str:
        """Classify error and update state. Returns 'retry_backoff' | 'failover' | 'cooldown_all'."""
        msg = str(exc)
        low = msg.lower()
        now = time.monotonic()

        with self._lock:
            if "api_key_invalid" in low or "invalid api key" in low or "401" in low or "403" in low:
                key_state.status = "invalid"
                key_state.last_error = "invalid_credential"
                logger.warning("Gemini %s marked invalid.", key_state.label)
                return "failover"

            if "429" in low or "resource_exhausted" in low or "quota" in low:
                retry_after = DEFAULT_COOLDOWN_SEC
                # Respect shared project quota: do NOT rotate keys to circumvent project limits
                if "project" in low or "per_day" in low or "quota" in low:
                    self._project_cooldown_until = now + retry_after
                    key_state.status = "cooldown"
                    key_state.cooldown_until = now + retry_after
                    logger.warning("Gemini project quota cooldown activated (%ss).", retry_after)
                    return "cooldown_all"
                key_state.status = "cooldown"
                key_state.cooldown_until = now + retry_after
                return "failover"

            if "500" in low or "502" in low or "503" in low or "timeout" in low:
                return "retry_backoff"

            key_state.status = "cooldown"
            key_state.cooldown_until = now + 15.0
            return "failover"

    def generate_text(
        self,
        *,
        contents: list[Any],
        user_id: str = "anonymous",
        farm_id: Optional[str] = None,
        language: str = "en",
        cache_query: Optional[str] = None,
        max_output_tokens: int = 350,
        client_factory: Optional[Callable[[str], Any]] = None,
    ) -> tuple[Optional[str], str]:
        """
        Execute a Gemini generate_content call with caching, deduplication,
        bounded backoff, and credential failover.
        Returns (text_or_none, response_mode) where response_mode is 'gemini' or 'local_fallback'.
        """
        if not self.has_configured_keys():
            return None, "local_fallback"

        if not self.check_user_rate_limit(user_id):
            logger.info("User %s hit Gemini rate limit; using local fallback.", user_id)
            return None, "local_fallback"

        cache_key = None
        if cache_query is not None:
            cache_key = self._build_cache_key(user_id, farm_id, language, cache_query)
            with self._lock:
                cached = self._response_cache.get(cache_key)
                if cached and time.monotonic() < cached[0]:
                    return cached[1], "gemini"

                # Deduplicate concurrent identical requests
                inflight_ev = self._inflight.get(cache_key)
                if inflight_ev is None:
                    inflight_ev = threading.Event()
                    self._inflight[cache_key] = inflight_ev
                    is_owner = True
                else:
                    is_owner = False

            if not is_owner:
                inflight_ev.wait(timeout=15.0)
                with self._lock:
                    cached = self._response_cache.get(cache_key)
                    if cached and time.monotonic() < cached[0]:
                        return cached[1], "gemini"
                return None, "local_fallback"

        try:
            text = self._execute_with_failover(
                contents=contents,
                max_output_tokens=max_output_tokens,
                client_factory=client_factory,
            )
            if text is not None:
                if cache_key is not None:
                    with self._lock:
                        self._response_cache[cache_key] = (time.monotonic() + GEMINI_CACHE_TTL_SEC, text)
                return text, "gemini"
            return None, "local_fallback"
        finally:
            if cache_key is not None:
                with self._lock:
                    ev = self._inflight.pop(cache_key, None)
                    if ev is not None:
                        ev.set()

    def _execute_with_failover(
        self,
        *,
        contents: list[Any],
        max_output_tokens: int,
        client_factory: Optional[Callable[[str], Any]],
    ) -> Optional[str]:
        model_name = settings.llm_model or "gemini-2.0-flash"
        max_key_attempts = max(1, len(self._keys))

        for _ in range(max_key_attempts):
            key_state = self._get_healthy_key()
            if key_state is None:
                return None

            for backoff_attempt in range(2):
                try:
                    if client_factory is not None:
                        client = client_factory(key_state.secret)
                        resp = client.models.generate_content(
                            model=model_name,
                            contents=contents,
                        )
                    else:
                        from google import genai
                        from google.genai import types
                        with self._lock:
                            client = self._clients.get(key_state.secret)
                            if client is None:
                                client = genai.Client(
                                    api_key=key_state.secret,
                                    http_options={"api_version": "v1beta"},
                                )
                                self._clients[key_state.secret] = client
                        config_kwargs: dict[str, Any] = {
                            "max_output_tokens": max(max_output_tokens, 450),
                        }
                        thinking_budget = getattr(settings, "gemini_thinking_budget", None)
                        if thinking_budget is not None and thinking_budget >= 0 and hasattr(types, "ThinkingConfig"):
                            config_kwargs["thinking_config"] = types.ThinkingConfig(
                                thinking_budget=int(thinking_budget)
                            )
                        resp = client.models.generate_content(
                            model=model_name,
                            contents=contents,
                            config=types.GenerateContentConfig(**config_kwargs),
                        )
                    text = (getattr(resp, "text", None) or "").strip()
                    if text:
                        return text
                    return None
                except Exception as exc:
                    action = self._mark_key_error(key_state, exc)
                    if action == "retry_backoff" and backoff_attempt == 0:
                        time.sleep(0.5)
                        continue
                    if action == "cooldown_all":
                        return None
                    break
        return None


    def generate_multimodal(
        self,
        *,
        contents: list[Any],
        response_mime_type: str = "application/json",
        max_output_tokens: int = 2048,
    ) -> tuple[Optional[str], str]:
        """
        Execute a Gemini generate_content call with image/multimodal content and key failover.
        Returns (text_or_none, response_mode).
        """
        if not self.has_configured_keys():
            return None, "local_fallback"

        model_name = settings.llm_model or "gemini-2.0-flash"
        max_key_attempts = max(1, len(self._keys))

        for _ in range(max_key_attempts):
            key_state = self._get_healthy_key()
            if key_state is None:
                return None, "local_fallback"
            for backoff_attempt in range(2):
                try:
                    from google import genai
                    from google.genai import types
                    with self._lock:
                        client = self._clients.get(key_state.secret)
                        if client is None:
                            client = genai.Client(
                                api_key=key_state.secret,
                                http_options={"api_version": "v1beta"},
                            )
                            self._clients[key_state.secret] = client
                    config_kwargs: dict[str, Any] = {
                        "max_output_tokens": max(max_output_tokens, 2048),
                        "response_mime_type": response_mime_type,
                    }
                    thinking_budget = getattr(settings, "gemini_thinking_budget", None)
                    if thinking_budget is not None and thinking_budget >= 0 and hasattr(types, "ThinkingConfig"):
                        config_kwargs["thinking_config"] = types.ThinkingConfig(
                            thinking_budget=int(thinking_budget)
                        )
                    resp = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=types.GenerateContentConfig(**config_kwargs),
                    )
                    text = (getattr(resp, "text", None) or "").strip()
                    if text:
                        return text, "gemini"
                    return None, "local_fallback"
                except Exception as exc:
                    action = self._mark_key_error(key_state, exc)
                    if action == "retry_backoff" and backoff_attempt == 0:
                        time.sleep(0.5)
                        continue
                    if action == "cooldown_all":
                        return None, "local_fallback"
                    break  # failover to next key
        return None, "local_fallback"


gemini_manager = GeminiCredentialManager()
