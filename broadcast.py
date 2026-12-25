# handler/broadcast.py
"""/broadcast (owner only): reply to a post to send it to every user."""
import asyncio
import logging
import time

from aiogram import Bot, F, Router
from aiogram.exceptions import (TelegramAPIError, TelegramBadRequest, TelegramForbiddenError,
                                TelegramRetryAfter)
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from database import user_info
from helper import ui
from helper.filters import IsOwner

router = Router(name="broadcast")
router.message.filter(F.chat.type == "private", IsOwner())
router.callback_query.filter(IsOwner())
DELAY = 0.05  # about 20 messages per second, under Telegram's limit
REFRESH = 2
_job = {"running": False, "stop": False}


def url_buttons(markup):
    """Keep link buttons; callback buttons of other bots cannot work here."""
    if not markup:
        return None
    rows = [[b for b in row if b.url] for row in markup.inline_keyboard]
    rows = [row for row in rows if row]
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


async def deliver(bot: Bot, user_id: int, source: Message, markup) -> str:
    for _ in range(3):
        try:
            # copy_message sends the post without a "forwarded from" header.
            await bot.copy_message(user_id, source.chat.id, source.message_id,
                                   reply_markup=markup)
            return "sent"
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after + 1)
        except TelegramForbiddenError:
            return "blocked"
        except TelegramAPIError as error:
            logging.info("Broadcast to %s failed: %s", user_id, error)
            return "failed"
    return "failed"


def report(title: str, stats: dict, total: int) -> str:
    done = sum(stats.values())
    return (f"{title}\n{ui.bar(done, total)}\n\nTotal: {total}\nDone: {done}\n"
            f"✅ Received: {stats['sent']}\n🚫 Blocked the bot: {stats['blocked']}\n"
            f"❌ Failed: {stats['failed']}")


async def update(status: Message, text: str, markup=None) -> None:
    try:
        await status.edit_text(ui.tiny(text), reply_markup=markup)
    except (TelegramBadRequest, TelegramRetryAfter) as error:
        logging.debug("Progress not updated: %s", error)


@router.message(Command("broadcast"))
async def broadcast(message: Message, state: FSMContext, bot: Bot):
    await state.clear()
    source = message.reply_to_message
    if not source:
        await ui.send(message, "Reply to the post you want to send with /broadcast")
        return
    if _job["running"]:
        await ui.send(message, "⏳ A broadcast is already running.")
        return
    _job.update(running=True, stop=False)
    stats = {"sent": 0, "blocked": 0, "failed": 0}
    try:
        users = await user_info.all_ids()
        total = len(users)
        stop = ui.kb([ui.btn("⏹ Stop", "bc:stop")])
        status = await message.answer(
            ui.tiny(report("📣 <b>Broadcasting…</b>", stats, total)), reply_markup=stop)
        markup = url_buttons(source.reply_markup)
        refreshed = time.monotonic()
        for user_id in users:
            if _job["stop"]:
                break
            stats[await deliver(bot, user_id, source, markup)] += 1
            if time.monotonic() - refreshed >= REFRESH:
                await update(status, report("📣 <b>Broadcasting…</b>", stats, total), stop)
                refreshed = time.monotonic()
            await asyncio.sleep(DELAY)
        title = "⏹ <b>Broadcast stopped</b>" if _job["stop"] else "✅ <b>Broadcast complete</b>"
        await update(status, report(title, stats, total), ui.kb([ui.CLOSE]))
    finally:
        _job["running"] = False


@router.callback_query(F.data == "bc:stop")
async def stop_broadcast(query: CallbackQuery):
    _job["stop"] = True
    await ui.alert(query, "Stopping the broadcast.")
