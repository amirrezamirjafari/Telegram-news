import importlib
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from unittest.mock import Mock, patch

import database
import config


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        fd = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        fd.close()
        database.DB_PATH = Path(fd.name)
        database.init_db()

    def tearDown(self):
        database.DB_PATH.unlink(missing_ok=True)

    def test_post_is_deduplicated(self):
        first = database.save_post(
            "forexnews", 10, "test", "2026-01-01T00:00:00+00:00",
            "https://t.me/forexnews/10",
        )
        second = database.save_post(
            "forexnews", 10, "test", "2026-01-01T00:00:00+00:00",
            "https://t.me/forexnews/10",
        )
        self.assertTrue(first)
        self.assertFalse(second)
        self.assertEqual(len(database.latest_posts("forexnews")), 1)

    def test_near_duplicate_detection_preserves_number_differences(self):
        examples = (
            (
                "EUR/USD climbs to 1.0850 as traders react to the latest market news",
                "EUR/USD climbs to 1.0950 as traders react to the latest market news",
            ),
            (
                "The Fed raises rates by 25 bp as inflation data surprises markets",
                "The Fed raises rates by 50 bp as inflation data surprises markets",
            ),
        )
        for index, (first, second) in enumerate(examples, 1):
            with self.subTest(first=first):
                first_hash = database.normalize_for_comparison(first)
                normalized_first = database.normalize_for_comparison(first)
                normalized_second = database.normalize_for_comparison(second)
                database.save_post(
                    "markets", index, first, "2026-01-01T00:00:00+00:00", ""
                )
                database.mark_post_relevant("markets", index, True, first_hash)
                duplicate = database.find_duplicate(
                    normalized_second,
                    normalized_second,
                    "wire",
                    index,
                )
                self.assertIsNone(duplicate)

    def test_near_duplicate_detection_allows_wording_changes_with_same_numbers(self):
        first = (
            "The Federal Reserve raises rates by 25 bp after inflation "
            "surprises analysts and rattles financial markets today."
        )
        second = (
            "Federal Reserve raises rates by 25 bp after inflation surprises "
            "analysts and rattles financial markets today."
        )
        database.save_post("markets", 50, first, "2026-01-01T00:00:00+00:00", "")
        database.mark_post_relevant(
            "markets", 50, True, database.normalize_for_comparison(first)
        )
        duplicate = database.find_duplicate(
            database.normalize_for_comparison(second),
            database.normalize_for_comparison(second),
            "wire",
            51,
        )
        self.assertIsNotNone(duplicate)
        self.assertEqual(duplicate[3], "near")

    def test_quick_similarity_bounds_skip_full_ratio_calculation(self):
        text = (
            "The original financial report describes a central bank decision "
            "that moved markets during the afternoon trading session."
        )
        database.save_post("markets", 80, text, "2026-01-01T00:00:00+00:00", "")
        database.mark_post_relevant("markets", 80, True, "different-hash")
        matcher = Mock()
        matcher.real_quick_ratio.return_value = 0.5
        matcher.quick_ratio.return_value = 0.5
        with patch("difflib.SequenceMatcher", return_value=matcher):
            duplicate = database.find_duplicate(
                "Another unrelated report about changing conditions and "
                "different developments in a separate market sector today.",
                "candidate-hash",
                "wire",
                81,
            )
        self.assertIsNone(duplicate)
        matcher.ratio.assert_not_called()
        self.assertEqual(database.DUPLICATE_CANDIDATE_LIMIT, 300)

    def test_subscriber_subscription(self):
        database.add_subscriber(123)
        self.assertIn(123, database.active_subscribers())
        database.remove_subscriber(123)
        self.assertNotIn(123, database.active_subscribers())

    def test_channel_has_posts_and_global_posts(self):
        self.assertFalse(database.has_posts())
        self.assertFalse(database.channel_has_posts("markets"))
        database.save_post("Markets", 8, "headline", "2026-01-01", "")
        self.assertTrue(database.has_posts())
        self.assertTrue(database.channel_has_posts("markets"))

    def test_latest_news_excludes_posts_outside_configured_window(self):
        now = datetime.now(timezone.utc)
        old_date = (now - timedelta(hours=72)).isoformat(timespec="seconds")
        recent_date = (now - timedelta(hours=12)).isoformat(timespec="seconds")
        old_analysis = {
            "impact_score": 99,
            "impact_level": "high",
            "sentiment": "bullish",
            "affected_assets": [],
            "fundamental_analysis": "",
            "sentiment_analysis": "",
            "chart_impact": "",
            "confidence": 80,
            "rationale": "",
        }
        recent_analysis = {**old_analysis, "impact_score": 20}
        database.save_post("markets", 70, "old headline", old_date, "")
        database.mark_post_relevant("markets", 70, True)
        database.save_analysis("markets", 70, old_analysis)
        database.save_post("markets", 71, "recent headline", recent_date, "")
        database.mark_post_relevant("markets", 71, True)
        database.save_analysis("markets", 71, recent_analysis)

        news = database.latest_news(limit=10)
        self.assertEqual([post[1] for post in news], [71])

    def test_purge_removes_old_complete_posts_and_keeps_recent_or_retrying_posts(self):
        old_date = "2026-01-01T00:00:00+00:00"
        database.save_post("markets", 90, "old complete", old_date, "")
        database.mark_post_relevant("markets", 90, True)
        database.save_analysis("markets", 90, {"impact_score": 50})

        database.save_post("markets", 91, "recent complete", old_date, "")
        database.mark_post_relevant("markets", 91, True)
        database.save_analysis("markets", 91, {"impact_score": 50})

        database.save_post("markets", 92, "old retrying", old_date, "")
        database.mark_post_relevant("markets", 92, True)
        database.begin_analysis_attempt("markets", 92, max_attempts=5)
        database.save_analysis_error(
            "markets", 92, "temporary", retry_after_seconds=3600
        )
        with database.connect() as connection:
            connection.execute(
                "UPDATE posts SET seen_at=? WHERE message_id IN (90, 92)",
                (old_date,),
            )
            connection.commit()

        deleted = database.purge_old_posts(days=30)
        with database.connect() as connection:
            remaining = {
                row[0]
                for row in connection.execute(
                    "SELECT message_id FROM posts"
                ).fetchall()
            }
        self.assertEqual(deleted, 1)
        self.assertEqual(remaining, {91, 92})

    def test_retention_configuration_has_a_fourteen_day_minimum(self):
        with patch.dict(os.environ, {"RETENTION_DAYS": "5"}):
            importlib.reload(config)
            self.assertEqual(config.RETENTION_DAYS, 14)
        importlib.reload(config)

    def test_analysis_retries_are_scheduled_and_capped(self):
        database.save_post(
            "forexnews", 20, "Bank rates change",
            "2026-01-01T00:00:00+00:00", "",
        )

        for expected_attempt in range(1, 6):
            attempt = database.begin_analysis_attempt(
                "forexnews", 20, max_attempts=5
            )
            self.assertEqual(attempt, expected_attempt)
            retry_delay = 0 if expected_attempt < 5 else None
            database.save_analysis_error(
                "forexnews", 20, "temporary failure",
                retry_after_seconds=retry_delay,
            )

        self.assertEqual(database.retryable_posts(max_attempts=5), [])
        self.assertIsNone(
            database.begin_analysis_attempt("forexnews", 20, max_attempts=5)
        )

    def test_interrupted_analysis_is_requeued_after_recovery(self):
        database.save_post(
            "forexnews", 21, "Bank rates change",
            "2026-01-01T00:00:00+00:00", "",
        )
        database.begin_analysis_attempt("forexnews", 21, max_attempts=5)

        database.recover_interrupted_analyses(max_attempts=5)

        self.assertEqual(
            [(post[0], post[1]) for post in database.retryable_posts(5)],
            [("forexnews", 21)],
        )


if __name__ == "__main__":
    unittest.main()
