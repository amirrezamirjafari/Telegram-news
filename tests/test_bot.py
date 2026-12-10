import unittest
import logging
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import bot
from telegram.error import RetryAfter


class BotAuthorizationTest(unittest.TestCase):
    def test_is_authorized_fails_closed_without_owner_id(self):
        update = SimpleNamespace(effective_chat=SimpleNamespace(id=123))
        with patch.object(bot.config, "OWNER_ID", 0):
            self.assertFalse(bot.is_authorized(update))

    def test_is_authorized_requires_matching_chat_id(self):
        update = SimpleNamespace(effective_chat=SimpleNamespace(id=123))
        with patch.object(bot.config, "OWNER_ID", 456):
            self.assertFalse(bot.is_authorized(update))
        with patch.object(bot.config, "OWNER_ID", 123):
            self.assertTrue(bot.is_authorized(update))

    def test_main_requires_owner_id(self):
        with patch.object(bot.config, "BOT_TOKEN", "test-token"), patch.object(
            bot.config, "OWNER_ID", 0
        ):
            with self.assertRaisesRegex(RuntimeError, "^OWNER_ID is required$"):
                bot.main()

    def test_latest_reply_waits_and_retries_once_after_rate_limit(self):
        message = SimpleNamespace(
            reply_text=AsyncMock(side_effect=[RetryAfter(2), None])
        )
        with patch("bot.asyncio.sleep", new_callable=AsyncMock) as sleep:
            import asyncio

            asyncio.run(bot._reply_with_retry(message, "latest"))
        self.assertEqual(message.reply_text.await_count, 2)
        self.assertEqual(
            [call.args[0] for call in sleep.await_args_list],
            [2, 0.4],
        )

    def test_database_path_warning_for_railway_without_mount(self):
        test_logger = logging.getLogger("database-path-test")
        with patch.object(bot.config, "RAILWAY_ENVIRONMENT", "production"), patch.object(
            bot.config, "RAILWAY_PROJECT_ID", ""
        ), patch.object(bot.config, "DB_PATH_SETTING", ""):
            with self.assertLogs(test_logger, level="INFO") as logs:
                bot.config.log_database_path(test_logger, Path("news.db"))
        self.assertIn("Database path:", logs.output[0])
        self.assertIn("data will be lost on redeploy", logs.output[1])


if __name__ == "__main__":
    unittest.main()
