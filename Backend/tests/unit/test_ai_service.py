"""
maḥṣūl — Unit tests for AI service
Tests text formatting, speech text generation, and AgriCopilot reply structure.
No real Gemini API calls made.
"""
from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch


class TestFormatFarmerResponseText(unittest.TestCase):

    def _fmt(self, text):
        from app.services.ai_service import format_farmer_response_text
        return format_farmer_response_text(text)

    def test_strips_bold_markdown(self):
        result = self._fmt("Your **pH** is too high")
        self.assertNotIn("**", result)
        self.assertIn("pH", result)

    def test_strips_heading_markdown(self):
        result = self._fmt("## Water Management\nCheck your EC daily.")
        self.assertNotIn("##", result)
        self.assertIn("Water Management", result)
        self.assertIn("Check your EC daily", result)

    def test_strips_code_backticks(self):
        result = self._fmt("Run `python manage.py` to check status.")
        self.assertNotIn("`", result)
        self.assertIn("python manage.py", result)

    def test_strips_fenced_code_block(self):
        result = self._fmt("Here:\n```python\nprint('hello')\n```\nDone.")
        self.assertNotIn("```", result)
        self.assertIn("Done", result)

    def test_strips_html_tags(self):
        result = self._fmt("EC is <b>high</b> today.")
        self.assertNotIn("<b>", result)
        self.assertNotIn("</b>", result)
        self.assertIn("high", result)

    def test_preserves_ph_value(self):
        result = self._fmt("Target pH 6.2 for lettuce")
        self.assertIn("pH 6.2", result)

    def test_preserves_ec_value(self):
        result = self._fmt("Set EC to 1.5 mS/cm")
        self.assertIn("1.5 mS/cm", result)

    def test_preserves_temperature(self):
        result = self._fmt("Keep water at 24°C")
        self.assertIn("24°C", result)

    def test_preserves_arabic_unicode(self):
        result = self._fmt("الحموضة pH 6.2 مناسبة للخس")
        self.assertIn("الحموضة", result)
        self.assertIn("pH 6.2", result)

    def test_preserves_hindi_unicode(self):
        result = self._fmt("पीएच 6.2 सही है लेट्यूस के लिए")
        self.assertIn("पीएच", result)

    def test_strips_markdown_table_dividers(self):
        table = "| Param | Value |\n|---|---|\n| pH | 6.2 |"
        result = self._fmt(table)
        self.assertNotIn("|---|---|", result)
        self.assertIn("pH", result)
        self.assertIn("6.2", result)

    def test_strips_markdown_link_keeps_text(self):
        result = self._fmt("See [Bologna study](https://example.com) for reference.")
        self.assertNotIn("https://example.com", result)
        self.assertIn("Bologna study", result)

    def test_empty_string_safe(self):
        result = self._fmt("")
        self.assertEqual(result, "")

    def test_none_safe(self):
        from app.services.ai_service import format_farmer_response_text
        result = format_farmer_response_text(None)  # type: ignore
        self.assertEqual(result, "")


class TestBuildSpeechText(unittest.TestCase):

    def _speech(self, text):
        from app.services.ai_service import build_speech_text
        return build_speech_text(text)

    def test_strips_url(self):
        result = self._speech("See https://example.com/report for details.")
        self.assertNotIn("https://", result)
        self.assertIn("for details", result)

    def test_strips_bullet_markers(self):
        result = self._speech("Steps:\n- Adjust pH\n- Check EC\n- Monitor temperature")
        self.assertNotIn("- ", result)
        self.assertIn("Adjust pH", result)

    def test_strips_bold_in_speech(self):
        result = self._speech("**Important**: Check pH now.")
        self.assertNotIn("**", result)
        self.assertIn("Important", result)

    def test_preserves_units_in_speech(self):
        result = self._speech("EC is 1.5 mS/cm and pH is 6.2 at 22°C")
        self.assertIn("1.5 mS/cm", result)
        self.assertIn("pH is 6.2", result)
        self.assertIn("22°C", result)

    def test_no_double_spaces(self):
        result = self._speech("Text  with   extra   spaces")
        self.assertNotIn("  ", result)


class TestGenerateCopilotReply(unittest.TestCase):
    """
    Tests for generate_copilot_reply() structure and fallback behavior.
    Gemini API calls are mocked; no network required.
    """

    REQUIRED_KEYS = {
        "message", "summary", "recommended_actions", "sources",
        "limitations", "language", "speech_text", "response_mode",
    }

    def _call(self, query="What pH should I use?", language="en",
              mock_gemini_text=None, mock_rag=None):
        from app.services.ai_service import generate_copilot_reply

        default_rag = {
            "intent": "ph_ec",
            "evidence": [{"type": "research", "content": "Target pH 5.5-6.5 for leafy greens."}],
            "sources": [{"title": "Hydroponic Guidelines", "type": "research"}],
            "limitations": [],
        }

        with patch("app.services.ai_service.retrieve_grounded_context",
                   return_value=mock_rag or default_rag):
            if mock_gemini_text is not None:
                mock_result = (mock_gemini_text, "gemini")
            else:
                mock_result = (None, "local_fallback")
            with patch("app.services.ai_service.gemini_manager") as mock_mgr:
                mock_mgr.generate_text.return_value = mock_result
                mock_mgr.has_configured_keys.return_value = mock_gemini_text is not None
                result = generate_copilot_reply(
                    user_text=query,
                    farm_context={"crop": "lettuce", "system_type": "hydroponics", "city": "Riyadh"},
                    analytics_snapshot=None,
                    history=[],
                    language=language,
                    user_id="test-user-uid",
                    farm_id="test-farm-uuid",
                )
        return result

    def test_returns_dict_with_all_keys(self):
        result = self._call()
        for key in self.REQUIRED_KEYS:
            self.assertIn(key, result, f"Missing key: {key}")

    def test_local_fallback_mode_no_gemini(self):
        result = self._call(mock_gemini_text=None)
        self.assertEqual(result["response_mode"], "local_fallback")
        self.assertIsInstance(result["message"], str)
        self.assertGreater(len(result["message"]), 10)

    def test_gemini_mode_returns_cleaned_text(self):
        gemini_raw = "## pH Recommendation\n**Target pH 6.0-6.5** for lettuce."
        result = self._call(mock_gemini_text=gemini_raw)
        self.assertEqual(result["response_mode"], "gemini")
        self.assertNotIn("##", result["message"])
        self.assertNotIn("**", result["message"])
        self.assertIn("pH", result["message"])

    def test_language_code_normalized(self):
        result = self._call(language="ar-SA")
        self.assertEqual(result["language"], "ar")

    def test_english_language(self):
        result = self._call(language="en")
        self.assertEqual(result["language"], "en")

    def test_hindi_language(self):
        result = self._call(language="hi")
        self.assertEqual(result["language"], "hi")

    def test_unsupported_language_falls_back_to_en(self):
        result = self._call(language="fr")
        self.assertEqual(result["language"], "en")

    def test_speech_text_has_no_bold(self):
        gemini_raw = "**Check pH** now. See https://example.com"
        result = self._call(mock_gemini_text=gemini_raw)
        self.assertNotIn("**", result["speech_text"])

    def test_speech_text_has_no_url(self):
        gemini_raw = "See https://example.com for details."
        result = self._call(mock_gemini_text=gemini_raw)
        self.assertNotIn("https://", result["speech_text"])

    def test_sources_is_list(self):
        result = self._call()
        self.assertIsInstance(result["sources"], list)

    def test_limitations_is_list(self):
        result = self._call()
        self.assertIsInstance(result["limitations"], list)

    def test_recommended_actions_is_list(self):
        result = self._call()
        self.assertIsInstance(result["recommended_actions"], list)

    def test_analytics_snapshot_populates_actions(self):
        from app.services.ai_service import generate_copilot_reply

        snapshot = {
            "health": {"score": 72, "status": "moderate"},
            "alerts": [],
            "recommendations": [
                {"action_text": "**Lower pH** to 6.0"},
                {"action_text": "Increase EC to 1.8 mS/cm"},
            ],
            "resources": {"freshwater_in_l": 50.0, "water_l_per_kg": 22.0},
            "yield": {"status": "predicted", "biomass_value": 85.0, "biomass_unit": "g"},
        }
        default_rag = {
            "intent": "general",
            "evidence": [],
            "sources": [],
            "limitations": [],
        }
        with patch("app.services.ai_service.retrieve_grounded_context", return_value=default_rag):
            with patch("app.services.ai_service.gemini_manager") as mock_mgr:
                mock_mgr.generate_text.return_value = (None, "local_fallback")
                result = generate_copilot_reply(
                    user_text="How is my farm?",
                    farm_context={"crop": "lettuce", "system_type": "hydroponics", "city": ""},
                    analytics_snapshot=snapshot,
                    history=[],
                    language="en",
                    user_id="user-z",
                    farm_id="farm-z",
                )
        # Actions should be populated from snapshot, stripped of **
        for action in result["recommended_actions"]:
            self.assertNotIn("**", action)

    def test_message_no_raw_markdown(self):
        gemini_raw = (
            "# Farm Report\n"
            "**pH** is 6.2, EC is 1.5 mS/cm.\n"
            "```\nSome code block\n```"
        )
        result = self._call(mock_gemini_text=gemini_raw)
        self.assertNotIn("#", result["message"])
        self.assertNotIn("**", result["message"])
        self.assertNotIn("```", result["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
