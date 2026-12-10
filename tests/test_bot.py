import unittest
from types import SimpleNamespace
from unittest.mock import patch

import bot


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


if __name__ == "__main__":
    unittest.main()
