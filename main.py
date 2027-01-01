
# main.py

import asyncio
import contextlib
import importlib
import logging
import os
import threading
import time

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeChat, ErrorEvent

from flask import Flask, jsonify

from config import config
from database import mongodb
from handler import addch, ban, broadcast, records, setting, show_links, start, unban
from helper import ui
from helper.filters import BanGate


# "del" is a Python keyword, so handler/del.py cannot use a normal import.
delete = importlib.import_module("handler.del")


# ---------------- Logging ----------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

log = logging.getLogger("linkbot")

STARTED = time.monotonic()


# ---------------- Flask Health Server ----------------

web_app = Flask(__name__)

bot_instance = None


@web_app.route("/", methods=["GET"])
def home():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Link Provider Bot Monitor</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">

        <style>
            body {
                background: #101827;
                color: white;
                font-family: Arial, sans-serif;
                display: flex;
                justify-content: center;
                align-items: center;
                min-height: 100vh;
                margin: 0;
            }

            .card {
                background: #1e293b;
                padding: 30px;
                border-radius: 15px;
                text-align: center;
                width: 85%;
                max-width: 400px;
            }

            h2 {
                color: #38bdf8;
            }

            #status {
                font-size: 20px;
                margin: 20px 0;
            }

            .small {
                color: #94a3b8;
                font-size: 13px;
            }
        </style>
    </head>

    <body>
        <div class="card">
            <h2>Link Provider Bot Monitor</h2>

            <div id="status">Checking status...</div>

            <p class="small" id="uptime">Please wait...</p>
        </div>

        <script>
            async function updateStatus() {
                try {
                    const response = await fetch('/health');
                    const data = await response.json();

                    document.getElementById('status').innerText =
                        data.bot_connected
                        ? '🟢 Bot Online'
                        : '🔴 Bot Offline';

                    document.getElementById('uptime').innerText =
                        'Uptime: ' + data.uptime_seconds + ' seconds';

                } catch (error) {
                    document.getElementById('status').innerText =
                        '🔴 Server Unavailable';
                }
            }

            updateStatus();
            setInterval(updateStatus, 10000);
        </script>
    </body>
    </html>
    """


@web_app.route("/health", methods=["GET", "HEAD"])
@web_app.route("/ping", methods=["GET", "HEAD"])
def health_check():

    connected = (
        bot_instance is not None
        and not bot_instance.session.closed
    )

    uptime = int(time.monotonic() - STARTED)

    response = {
        "status": "ok" if connected else "offline",
        "bot_connected": connected,
        "uptime_seconds": uptime
    }

    return jsonify(response), 200 if connected else 503


def start_health_server(bot: Bot):

    global bot_instance
    bot_instance = bot

    def run_server():
        port = int(os.environ.get("PORT", config.port))

        web_app.run(
            host="0.0.0.0",
            port=port,
            threaded=True,
            use_reloader=False
        )

    thread = threading.Thread(
        target=run_server,
        daemon=True,
        name="flask-health-server"
    )

    thread.start()

    log.info(
        "Flask health server starting on port %s",
        os.environ.get("PORT", config.port)
    )


# ---------------- Dispatcher ----------------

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


# ---------------- Error Handler ----------------

async def on_error(event: ErrorEvent):

    logging.error(
        "Unhandled error",
        exc_info=event.exception
    )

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


# ---------------- Bot Commands ----------------

async def set_commands(bot: Bot):

    def commands(items):
        return [
            BotCommand(
                command=c,
                description=ui.tiny(d)
            )
            for c, d in items
        ]

    start_only = [
        ("start", "Start the bot"),
        ("help", "How to use")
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

        await bot.set_my_commands(
            commands(start_only)
        )

        await bot.set_my_commands(
            commands(owner),
            scope=BotCommandScopeChat(
                chat_id=config.owner_id
            )
        )


# ---------------- Main ----------------

async def main():

    bot = Bot(
        config.bot_token,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML
        )
    )

    try:
        # Start Flask health server
        start_health_server(bot)

        # Connect MongoDB
        await mongodb.connect(
            config.mongo_uri,
            config.db_name
        )

        dp = build_dispatcher()

        await set_commands(bot)

        await bot.delete_webhook()

        log.info("Bot started successfully")

        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types()
        )

    finally:

        mongodb.close()

        await bot.session.close()

        log.info("Bot stopped")


if __name__ == "__main__":
    asyncio.run(main())
