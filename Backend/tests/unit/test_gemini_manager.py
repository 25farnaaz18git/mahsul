"""
maḥṣūl — Unit tests for GeminiCredentialManager
Tests key management, rate limiting, caching, and error classification.
No real Gemini API calls made.
"""
from __future__ import annotations

import threading
import time
import unittest
from unittest.mock import MagicMock, patch


class _FakeSettings:
    """Minimal settings stub."""
    gemini_api_key = ""
    gemini_api_key_1 = ""
    gemini_api_key_2 = ""
    gemini_api_key_3 = ""
    llm_model = "gemini-2.0-flash"


def _make_manager(keys: dict | None = None):
    """Return a fresh GeminiCredentialManager with stubbed settings."""
    from app.services import gemini_manager as _mod

    fake = _FakeSettings()
    if keys:
        for attr, val in keys.items():
            setattr(fake, attr, val)

    with patch.object(_mod, "settings", fake):
        from app.services.gemini_manager import GeminiCredentialManager
        mgr = GeminiCredentialManager()
        # patch _sync_keys_from_settings to use our fake settings
        def _sync(self=mgr):
            raw = [
                ("key_1", (fake.gemini_api_key_1 or "").strip()),
                ("key_2", (fake.gemini_api_key_2 or "").strip()),
                ("key_3", (fake.gemini_api_key_3 or "").strip()),
                ("key_default", (fake.gemini_api_key or "").strip()),
            ]
            seen: set[str] = set()
            candidates = []
            for label, val in raw:
                if val and val not in seen:
                    seen.add(val)
                    candidates.append((label, val))
            sig = tuple(v for _, v in candidates)
            if sig != mgr._loaded_signature:
                from app.services.gemini_manager import KeyState
                mgr._keys = [KeyState(label=lbl, secret=val) for lbl, val in candidates]
                mgr._loaded_signature = sig
                mgr._project_cooldown_until = 0.0

        mgr._sync_keys_from_settings = _sync
    # Populate _keys immediately so tests can access mgr._keys[0] directly
    _sync()
    return mgr


class TestHasConfiguredKeys(unittest.TestCase):

    def test_no_keys_returns_false(self):
        mgr = _make_manager()
        self.assertFalse(mgr.has_configured_keys())

    def test_single_key_returns_true(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        self.assertTrue(mgr.has_configured_keys())

    def test_duplicate_keys_deduplicated(self):
        mgr = _make_manager({
            "gemini_api_key_1": "AIza-test-key-X",
            "gemini_api_key_2": "AIza-test-key-X",  # same value
            "gemini_api_key_3": "AIza-test-key-Y",
        })
        self.assertTrue(mgr.has_configured_keys())
        self.assertEqual(len(mgr._keys), 2)  # deduplicated

    def test_whitespace_only_key_not_counted(self):
        mgr = _make_manager({"gemini_api_key_1": "   "})
        self.assertFalse(mgr.has_configured_keys())


class TestUserRateLimit(unittest.TestCase):

    def test_accepts_first_request(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        self.assertTrue(mgr.check_user_rate_limit("user-001"))

    def test_accepts_up_to_limit(self):
        from app.services.gemini_manager import GEMINI_USER_RATE_LIMIT
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        for i in range(GEMINI_USER_RATE_LIMIT):
            result = mgr.check_user_rate_limit("user-002")
            self.assertTrue(result, f"Request {i+1} should be allowed")

    def test_rejects_when_limit_exhausted(self):
        from app.services.gemini_manager import GEMINI_USER_RATE_LIMIT
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        # Fill up
        for _ in range(GEMINI_USER_RATE_LIMIT):
            mgr.check_user_rate_limit("user-003")
        # Next call must be rejected
        self.assertFalse(mgr.check_user_rate_limit("user-003"))

    def test_different_users_independent(self):
        from app.services.gemini_manager import GEMINI_USER_RATE_LIMIT
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        for _ in range(GEMINI_USER_RATE_LIMIT):
            mgr.check_user_rate_limit("user-A")
        # user-B not affected
        self.assertTrue(mgr.check_user_rate_limit("user-B"))


class TestHealthSummary(unittest.TestCase):

    def test_no_keys_summary_safe(self):
        mgr = _make_manager()
        h = mgr.get_health_summary()
        self.assertEqual(h["configured_count"], 0)
        self.assertFalse(h["project_cooldown_active"])
        self.assertEqual(h["keys"], [])

    def test_does_not_expose_key_values(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-SECRET-KEY-123"})
        h = mgr.get_health_summary()
        summary_str = str(h)
        self.assertNotIn("AIza-SECRET-KEY-123", summary_str)
        self.assertEqual(len(h["keys"]), 1)
        self.assertEqual(h["keys"][0]["label"], "key_1")
        self.assertIn(h["keys"][0]["status"], ("healthy", "cooldown", "invalid"))

    def test_key_status_shown_as_healthy_after_cooldown_expires(self):
        from app.services.gemini_manager import KeyState
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        # Manually set a cooldown that has already expired
        mgr._keys[0].status = "cooldown"
        mgr._keys[0].cooldown_until = time.monotonic() - 1.0  # already expired
        h = mgr.get_health_summary()
        self.assertEqual(h["keys"][0]["status"], "healthy")


class TestFarmCacheInvalidation(unittest.TestCase):

    def test_invalidate_increments_version(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        farm_id = "farm-uuid-123"
        self.assertEqual(mgr._farm_versions.get(farm_id, 0), 0)
        mgr.invalidate_farm_cache(farm_id)
        self.assertEqual(mgr._farm_versions.get(farm_id, 0), 1)
        mgr.invalidate_farm_cache(farm_id)
        self.assertEqual(mgr._farm_versions.get(farm_id, 0), 2)

    def test_invalidate_none_farm_id_safe(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        # Must not raise
        mgr.invalidate_farm_cache(None)

    def test_invalidate_evicts_matching_cache(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        farm_id = "farm-evict-test"
        fake_key = f"user-x|{farm_id}|0|en|abc12345"
        mgr._response_cache[fake_key] = (time.monotonic() + 100, "cached-text")
        mgr.invalidate_farm_cache(farm_id)
        # Cache entry should be evicted
        self.assertNotIn(fake_key, mgr._response_cache)


class TestErrorClassification(unittest.TestCase):

    def _get_key(self, mgr):
        """Force-load a key state from manager."""
        return mgr._keys[0]

    def test_401_marks_invalid(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        k = self._get_key(mgr)
        action = mgr._mark_key_error(k, Exception("401 Unauthorized: api_key_invalid"))
        self.assertEqual(k.status, "invalid")
        self.assertEqual(action, "failover")

    def test_403_marks_invalid(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        k = self._get_key(mgr)
        action = mgr._mark_key_error(k, Exception("403 Forbidden"))
        self.assertEqual(k.status, "invalid")

    def test_429_marks_cooldown(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        k = self._get_key(mgr)
        action = mgr._mark_key_error(k, Exception("429 Too Many Requests: resource_exhausted"))
        self.assertIn(k.status, ("cooldown",))
        self.assertIn(action, ("failover", "cooldown_all"))

    def test_503_returns_retry_backoff(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        k = self._get_key(mgr)
        action = mgr._mark_key_error(k, Exception("503 Service Unavailable"))
        self.assertEqual(action, "retry_backoff")

    def test_project_quota_activates_project_cooldown(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        k = self._get_key(mgr)
        action = mgr._mark_key_error(k, Exception("429 quota exceeded for project per_day"))
        self.assertEqual(action, "cooldown_all")
        self.assertGreater(mgr._project_cooldown_until, time.monotonic())


class TestGenerateText(unittest.TestCase):

    def test_no_keys_returns_local_fallback(self):
        mgr = _make_manager()
        text, mode = mgr.generate_text(
            contents=["Hello"],
            user_id="user-x",
        )
        self.assertIsNone(text)
        self.assertEqual(mode, "local_fallback")

    def test_cache_hit_returns_cached_value(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        cache_key = mgr._build_cache_key("user-x", "farm-1", "en", "my query")
        mgr._response_cache[cache_key] = (time.monotonic() + 60, "cached response text")

        mock_factory = MagicMock()
        text, mode = mgr.generate_text(
            contents=["my query"],
            user_id="user-x",
            farm_id="farm-1",
            language="en",
            cache_query="my query",
            client_factory=mock_factory,
        )
        self.assertEqual(text, "cached response text")
        self.assertEqual(mode, "gemini")
        mock_factory.assert_not_called()

    def test_rate_limit_returns_local_fallback(self):
        from app.services.gemini_manager import GEMINI_USER_RATE_LIMIT
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})
        for _ in range(GEMINI_USER_RATE_LIMIT):
            mgr.check_user_rate_limit("user-exhausted")
        text, mode = mgr.generate_text(
            contents=["test"],
            user_id="user-exhausted",
        )
        self.assertIsNone(text)
        self.assertEqual(mode, "local_fallback")

    def test_successful_call_returns_gemini_mode(self):
        mgr = _make_manager({"gemini_api_key_1": "AIza-test-key-1"})

        mock_resp = MagicMock()
        mock_resp.text = "AgriCopilot real response"
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp

        text, mode = mgr.generate_text(
            contents=["What is the pH target for lettuce?"],
            user_id="user-y",
            client_factory=lambda key: mock_client,
        )
        self.assertEqual(text, "AgriCopilot real response")
        self.assertEqual(mode, "gemini")

    def test_failover_to_second_key_on_key_429(self):
        mgr = _make_manager({
            "gemini_api_key_1": "AIza-test-key-1",
            "gemini_api_key_2": "AIza-test-key-2",
        })
        used_keys = []

        def _factory(secret: str):
            used_keys.append(secret)
            client = MagicMock()
            if secret == "AIza-test-key-1":
                client.models.generate_content.side_effect = Exception("429 Too Many Requests: rateLimitExceeded")
            else:
                resp = MagicMock()
                resp.text = "Recovered on key_2"
                client.models.generate_content.return_value = resp
            return client

        text, mode = mgr.generate_text(
            contents=["Test failover"],
            user_id="user-failover",
            client_factory=_factory,
        )
        self.assertEqual(text, "Recovered on key_2")
        self.assertEqual(mode, "gemini")
        self.assertEqual(used_keys, ["AIza-test-key-1", "AIza-test-key-2"])
        self.assertEqual(mgr._keys[0].status, "cooldown")
        self.assertEqual(mgr._keys[1].status, "healthy")


if __name__ == "__main__":
    unittest.main(verbosity=2)
