
# main.py

import asyncio
import contextlib
import importlib
import logging
import time

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeChat, ErrorEvent
from aiohttp import web

from config import config
from database import mongodb
from handler import addch, ban, broadcast, records, setting, show_links, start, unban
from helper import ui
from helper.filters import BanGate


# "del" is a Python keyword, so handler/del.py cannot use a normal import.
delete = importlib.import_module("handler.del")


STARTED = time.monotonic()


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    gate = BanGate()

    dp.message.outer_middleware(gate)
    dp.callback_query.outer_middleware(gate)

    # Commands come before setting's input handlers; fallback is always last.
    dp.include_routers(
        start.router,
        addch.router,
        delete.router,
        show_links.router,
        records.router,
        ban.router,
        unban.router,
        broadcast.router,
        setting.router,
        start.fallback
    )

    dp.errors.register(on_error)

    return dp


async def on_error(event: ErrorEvent):
    logging.error("Unhandled error", exc_info=event.exception)

    update = event.update

    with contextlib.suppress(Exception):
        if update.callback_query:
            await ui.alert(
                update.callback_query,
                "Something went wrong. Try again."
            )

        elif update.message and update.message.chat.type == "private":
            await ui.send(
                update.message,
                "⚠️ Something went wrong. Try again later."
            )


async def set_commands(bot: Bot):

    def commands(items):
        return [
            BotCommand(command=c, description=ui.tiny(d))
            for c, d in items
        ]

    start_only = [
        ("start", "Start the bot")
    ]

    owner = start_only + [
        ("addch", "Create a channel link"),
        ("del", "Delete a link"),
        ("show_links", "All links"),
        ("records", "User records"),
        ("setting", "Settings"),
        ("broadcast", "Send a post to all users"),
        ("ban", "Ban a user"),
        ("unban", "Unban a user")
    ]

    with contextlib.suppress(Exception):
        await bot.set_my_commands(commands(start_only))

        await bot.set_my_commands(
            commands(owner),
            scope=BotCommandScopeChat(chat_id=config.owner_id)
        )


# Health monitoring server
async def health_server() -> web.AppRunner:

    app = web.Application()

    async def home(_):
        return web.Response(
            text="Telegram Bot is Running!",
            status=200,
            content_type="text/plain"
        )

    async def health(_):
        return web.json_response({
            "status": "ok",
            "service": "Telegram Bot",
            "uptime_seconds": int(time.monotonic() - STARTED)
        })

    async def ping(_):
        return web.json_response({
            "status": "alive",
            "ping": "pong"
        })

    # Monitoring endpoints
    app.router.add_get("/", home)
    app.router.add_get("/health", health)
    app.router.add_get("/ping", ping)

    runner = web.AppRunner(
        app,
        access_log=None
    )

    await runner.setup()

    site = web.TCPSite(
        runner,
        host="0.0.0.0",
        port=config.port
    )

    await site.start()

    logging.info(
        "Health monitoring server started on port %s",
        config.port
    )

    return runner


async def main():

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s"
    )

    # Start health monitoring website
    runner = await health_server()

    bot = Bot(
        config.bot_token,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML
        )
    )

    try:
        # Connect database
        await mongodb.connect(
            config.mongo_uri,
            config.db_name
        )

        dp = build_dispatcher()

        # Register bot commands
        await set_commands(bot)

        await bot.delete_webhook()

        logging.info("Telegram bot started successfully")

        # Start polling
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types()
        )

    finally:
        logging.info("Shutting down bot...")

        mongodb.close()

        await bot.session.close()

        await runner.cleanup()

        logging.info("Shutdown completed")


if __name__ == "__main__":
    asyncio.run(main())
