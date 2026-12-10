import asyncio

from telethon import TelegramClient
from telethon.sessions import StringSession

import config


async def main():
    if not config.TELEGRAM_API_ID or not config.TELEGRAM_API_HASH:
        raise RuntimeError(
            "Set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env first"
        )
    client = TelegramClient(
        StringSession(),
        config.TELEGRAM_API_ID,
        config.TELEGRAM_API_HASH,
    )
    try:
        await client.start(phone=config.TELEGRAM_PHONE or None)
        print("Keep this session secret. Add it to Railway variables or .env.")
        print(f"TELEGRAM_SESSION={client.session.save()}")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
