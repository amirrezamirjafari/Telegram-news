import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import login
from telethon.sessions import StringSession


class LoginTest(unittest.TestCase):
    def test_login_emits_string_session_without_file_session(self):
        fake_client = SimpleNamespace(
            session=SimpleNamespace(save=lambda: "secret-session"),
            start=AsyncMock(),
            disconnect=AsyncMock(),
        )
        with patch.object(login, "TelegramClient", return_value=fake_client) as client_factory, patch(
            "builtins.print"
        ) as output, patch.object(login.config, "TELEGRAM_API_ID", 123), patch.object(
            login.config, "TELEGRAM_API_HASH", "hash"
        ):
            asyncio.run(login.main())

        self.assertIsInstance(client_factory.call_args.args[0], StringSession)
        output.assert_any_call("Keep this session secret. Add it to Railway variables or .env.")
        output.assert_any_call("TELEGRAM_SESSION=secret-session")
        fake_client.disconnect.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
