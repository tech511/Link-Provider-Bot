# handler/start.py
"""/start, fixed links, force-sub retry, join tracking and the Close button."""
import asyncio
import logging
import time
from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, ChatMemberUpdated, Message

from config import config
from database import link_info, setting_info, user_info
from database.mongodb import utcnow
from helper import tracker, ui
from helper.filters import is_staff
from helper.fsub import missing_channels

router = Router(name="start")
fallback = Router(name="fallback")  # must be included last
COOLDOWN = 5
_last = {}
_timers = set()


async def mark_expired(message: Message, token: str, seconds: int) -> None:
    """When the time is over, replace the join button with a new-link button."""
    await asyncio.sleep(seconds)
    try:
        await message.edit_caption(
            caption=ui.tiny("⌛ This temporary link has expired."),
            reply_markup=ui.kb([ui.btn("🔄 Get new link", f"retry:{token}")], [ui.CLOSE]))
    except TelegramAPIError:
        pass  # the user already closed the message


def expire_later(message, token: str, seconds: int) -> None:
    task = asyncio.create_task(mark_expired(message, token, seconds))
    _timers.add(task)
    task.add_done_callback(_timers.discard)


async def register(bot: Bot, user) -> None:
    if await user_info.save_user(user):
        tracker.new_user(bot, user)


def duration(seconds: int) -> str:
    if seconds % 3600 == 0:
        return f"{seconds // 3600} h"
    return f"{seconds // 60} min" if seconds % 60 == 0 else f"{seconds} s"


async def give_link(bot: Bot, user, message: Message, token: str) -> bool:
    """Returns True if a new screen was shown."""
    link = await link_info.get_by_token(token)
    if not link:
        await ui.send(message, "❌ This link does not exist or was deleted.", ui.kb([ui.CLOSE]))
        return False

    if not await is_staff(user.id):
        missing = await missing_channels(bot, user.id)
        if missing:
            tracker.history(bot, user, "Asked to join force-sub channels", link["title"])
            rows = [[ui.btn(f"📢 Join {c['title'][:30]}", url=c["link"])] for c in missing]
            await ui.send_photo(
                message, "🔒 Join the channels below, then press <b>Try again</b>.",
                ui.kb(*rows, [ui.btn("🔄 Try again", f"retry:{token}")], [ui.CLOSE]))
            return True

    now = time.monotonic()
    if now - _last.get(user.id, -COOLDOWN) < COOLDOWN:
        await ui.send(message, "⏳ Please wait a few seconds and try again.")
        return False
    if len(_last) > 5000:
        _last.clear()
    _last[user.id] = now

    seconds = (await setting_info.get())["link_expiry"]
    try:
        invite = await bot.create_chat_invite_link(
            link["channel_id"], name=token[:32], member_limit=1,
            expire_date=utcnow() + timedelta(seconds=seconds))
    except TelegramAPIError as error:
        logging.warning("Invite failed for %s: %s", link["channel_id"], error)
        await ui.send(message, "⚠️ Could not create the link. Try again later.")
        return False
    await link_info.record_use(token, user.id)
    tracker.history(bot, user, "Temporary link generated", link["title"])
    sent = await ui.send_photo(
        message,
        f"✅ <b>{ui.raw(link['title'])}</b>\n\nYour temporary link is ready.\n"
        f"It works once and expires in {duration(seconds)}.",
        ui.kb([ui.btn("📢 Join channel", url=invite.invite_link)], [ui.CLOSE]))
    expire_later(sent, token, seconds)
    return True


@router.message(CommandStart(), F.chat.type == "private")
async def start(message: Message, command: CommandObject, state: FSMContext, bot: Bot):
    await state.clear()
    user = message.from_user
    await register(bot, user)
    token = command.args or ""
    if token.startswith("L_"):
        await give_link(bot, user, message, token)
        return
    updates = ([ui.btn("📢 Update channel", url=config.update_channel_url)]
               if config.update_channel_url else [])
    await ui.send_photo(
        message,
        f"👋 Hello <b>{ui.raw(user.first_name)}</b>!\n\n"
        "I give secure, temporary invite links to channels.\n"
        "Open a channel's link to get started.",
        ui.kb(updates, [ui.CLOSE]))


@router.message(Command("help"), F.chat.type == "private")
async def help_command(message: Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    text = ("❓ <b>Help</b>\n\nOpen a channel's link to get a temporary invite. "
            "When it expires, press <b>Get new link</b>.")
    if await is_staff(user_id):
        text += "\n\n<b>Admin</b>\n/addch — new link\n/del — delete a link\n/records — users"
    if user_id == config.owner_id:
        text += ("\n\n<b>Owner</b>\n/setting — control panel\n/show_links — all links\n"
                 "/broadcast — reply to a post\n/ban and /unban — manage users")
    await ui.send_photo(message, text, ui.kb([ui.CLOSE]))


@router.callback_query(F.data.startswith("retry:"))
async def retry(query: CallbackQuery, bot: Bot):
    token = query.data.split(":", 1)[1]
    if not await is_staff(query.from_user.id) and await missing_channels(bot, query.from_user.id):
        await ui.alert(query, "You have not joined every channel yet.")
        return
    await ui.alert(query)
    await register(bot, query.from_user)
    if not await give_link(bot, query.from_user, query.message, token):
        return
    try:
        await query.message.delete()
    except TelegramAPIError:
        pass


@router.chat_member()
async def track_join(event: ChatMemberUpdated, bot: Bot):
    invite = event.invite_link
    if (invite and invite.name and invite.name.startswith("L_")
            and event.old_chat_member.status in ("left", "kicked")
            and event.new_chat_member.status == "member"):
        link = await link_info.get_by_token(invite.name)
        if link:
            tracker.history(bot, event.new_chat_member.user, "Joined the channel", link["title"])


@router.callback_query(F.data == "close")
async def close(query: CallbackQuery, state: FSMContext):
    await state.clear()
    await ui.alert(query)
    try:
        await query.message.delete()
    except TelegramAPIError:
        await ui.edit(query, "Closed.")


@fallback.callback_query()
async def unknown(query: CallbackQuery):
    await ui.alert(query, "This button is not available to you.")
