import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import config
from model_api import ModelAPIError, analyze_news


ANALYSIS = {
    "impact_level": "medium",
    "impact_score": 55,
    "sentiment": "neutral",
    "affected_assets": ["EUR/USD"],
    "fundamental_analysis": "آثار احتمالی",
    "sentiment_analysis": "خنثی",
    "chart_impact": "نامشخص",
    "confidence": 60,
    "rationale": "اطلاعات محدود است",
}

MODEL_RESULT = {
    "is_advertisement": False,
    "advertisement_reason": "",
    "is_persian": False,
    "analysis": ANALYSIS,
}


class ModelAPITest(unittest.TestCase):
    def _analyze_content(self, content):
        response = io.BytesIO(
            json.dumps(
                {"choices": [{"message": {"content": content}}]}
            ).encode("utf-8")
        )
        with patch.object(config, "MODEL_API_KEY", "test-token"), patch(
            "model_api.urlopen", return_value=response
        ):
            return analyze_news("Markets move", "markets")

    def test_posts_to_configured_openai_compatible_endpoint(self):
        response = io.BytesIO(
            json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    MODEL_RESULT, ensure_ascii=False
                                )
                            }
                        }
                    ]
                }
            ).encode("utf-8")
        )
        with patch.object(
            config, "MODEL_API_BASE_URL", "https://example.test/api/v1/"
        ), patch.object(
            config, "MODEL_API_KEY", "test-token"
        ), patch.object(
            config, "MODEL_NAME", "manageit/qwen3.8-27b"
        ), patch(
            "model_api.urlopen", return_value=response
        ) as urlopen:
            result = analyze_news("Bank rates change", "markets")

        request = urlopen.call_args.args[0]
        body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(
            request.full_url,
            "https://example.test/api/v1/chat/completions",
        )
        self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
        self.assertEqual(body["model"], "manageit/qwen3.8-27b")
        self.assertEqual(result, MODEL_RESULT)

    def test_requires_api_key(self):
        with patch.object(config, "MODEL_API_KEY", ""):
            with self.assertRaisesRegex(ModelAPIError, "MODEL_API_KEY"):
                analyze_news("Bank rates change")

    def test_rate_limit_error_is_retryable_and_reads_retry_after(self):
        error = HTTPError(
            "https://example.test/api/v1/chat/completions",
            429,
            "Rate limited",
            {"Retry-After": "3"},
            None,
        )
        with patch.object(config, "MODEL_API_KEY", "test-token"), patch(
            "model_api.urlopen", side_effect=error
        ):
            with self.assertRaises(ModelAPIError) as raised:
                analyze_news("Bank rates change")

        self.assertTrue(raised.exception.retryable)
        self.assertEqual(raised.exception.retry_after_seconds, 3)

    def test_parses_fenced_think_and_prose_wrapped_json(self):
        wrapped = json.dumps(MODEL_RESULT)
        for content in (
            f"```json\n{wrapped}\n```",
            f"<think>reasoning before output</think>\n{wrapped}",
            f"Here is the result:\n{wrapped}\nEnd of response.",
        ):
            with self.subTest(content=content[:20]):
                self.assertEqual(self._analyze_content(content), MODEL_RESULT)

    def test_coerces_scores_normalizes_enums_and_defaults_assets(self):
        analysis = {
            **ANALYSIS,
            "impact_level": " High ",
            "sentiment": " BULLISH ",
            "impact_score": 85.0,
            "confidence": "85",
            "affected_assets": None,
        }
        response = {**MODEL_RESULT, "analysis": analysis}
        result = self._analyze_content(json.dumps(response))
        self.assertEqual(result["analysis"]["impact_level"], "high")
        self.assertEqual(result["analysis"]["sentiment"], "bullish")
        self.assertEqual(result["analysis"]["impact_score"], 85)
        self.assertEqual(result["analysis"]["confidence"], 85)
        self.assertEqual(result["analysis"]["affected_assets"], [])

    def test_score_values_are_clamped_and_booleans_rejected(self):
        analysis = {
            **ANALYSIS,
            "impact_score": "-5",
            "confidence": "110.0",
        }
        result = self._analyze_content(
            json.dumps({**MODEL_RESULT, "analysis": analysis})
        )
        self.assertEqual(result["analysis"]["impact_score"], 0)
        self.assertEqual(result["analysis"]["confidence"], 100)

        invalid = {**ANALYSIS, "impact_score": True}
        with self.assertRaises(ModelAPIError):
            self._analyze_content(
                json.dumps({**MODEL_RESULT, "analysis": invalid})
            )


if __name__ == "__main__":
    unittest.main()
