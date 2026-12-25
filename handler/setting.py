# handler/setting.py
"""/setting (owner only): the control panel."""
import platform
import re
import time

import aiogram
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from config import config
from database import ban_user, link_info, mongodb, setting_info, user_info
from helper import ui
from helper.chats import resolve_channel
from helper.filters import IsOwner

router = Router(name="setting")
router.message.filter(F.chat.type == "private", IsOwner())
router.callback_query.filter(IsOwner())
STARTED = time.monotonic()


class Input(StatesGroup):
    fsub = State()
    log_channel = State()
    history_channel = State()
    db_channel = State()
    expiry = State()
    admin = State()


def footer(back: str = "set:home") -> list:
    return [ui.btn("🔙 Back", back), ui.CLOSE]


def uptime() -> str:
    seconds = int(time.monotonic() - STARTED)
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    return f"{days}d {hours}h {rest // 60}m"


def size(value: float) -> str:
    for unit in ("B", "KB", "MB"):
        if value < 1024:
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.2f} GB"


async def home_view():
    text = "⚙️ <b>Settings</b>\n\nChoose what you want to manage."
    b = ui.btn
    return text, ui.kb(
        [b("🗄 DB state", "set:db"), b("📢 Force sub", "set:fsub")],
        [b("📝 Log channel", "set:ch:log_channel"), b("📜 History channel", "set:ch:history_channel")],
        [b("⏱ Link expiry", "set:exp"), b("👮 Add admin", "set:adm")],
        [b("📊 Bot status", "set:status"), b("🗃 DB channel", "set:ch:db_channel")],
        [ui.CLOSE])


async def db_view():
    database = mongodb.db()
    try:
        started = time.perf_counter()
        await database.command("ping")
        ping = (time.perf_counter() - started) * 1000
        stats = await database.command("dbStats")
    except Exception as error:  # show the failure instead of crashing
        return (f"🗄 <b>Database</b>\n\n🔴 Not reachable ({type(error).__name__}).",
                ui.kb([ui.btn("🔄 Refresh", "set:db")], footer()))
    used = stats.get("dataSize", 0) + stats.get("indexSize", 0)
    limit = config.db_limit_mb * 1024 * 1024
    text = (f"🗄 <b>Database</b>\n\n🟢 Connected\nPing: {ping:.0f} ms\n"
            f"Name: <code>{config.db_name}</code>\n\n{ui.bar(used, limit)}\n"
            f"Used: {size(used)}\nLeft: {size(max(0, limit - used))}\nLimit: {size(limit)}\n\n"
            f"Collections: {stats.get('collections', 0)}\nDocuments: {stats.get('objects', 0)}\n"
            f"Data: {size(stats.get('dataSize', 0))}\nIndexes: {size(stats.get('indexSize', 0))}\n"
            f"Disk storage: {size(stats.get('storageSize', 0))}")
    return text, ui.kb([ui.btn("🔄 Refresh", "set:db")], footer())


async def status_view():
    cfg = await setting_info.get()
    members, requests = await link_info.totals()
    text = (f"📊 <b>Bot status</b>\n\n👥 Users: {await user_info.count_users()}\n"
            f"🚫 Banned: {await ban_user.count_banned()}\n👮 Admins: {len(cfg['admins'])}\n"
            f"📢 Force-sub channels: {len(cfg['fsub'])}/{setting_info.FSUB_LIMIT}\n"
            f"🔗 Fixed links: {await link_info.count_links()}\n🙋 Link members: {members}\n"
            f"🎟 Temporary links made: {requests}\n⏱ Uptime: {uptime()}\n\n"
            f"Python {platform.python_version()} · Aiogram {aiogram.__version__}")
    return text, ui.kb([ui.btn("🔄 Refresh", "set:status")], footer())


async def fsub_view():
    channels = (await setting_info.get())["fsub"]
    lines = [f"{i}. {ui.raw(c['title'])} (<code>{c['id']}</code>)"
             for i, c in enumerate(channels, 1)]
    text = (f"📢 <b>Force sub</b> ({len(channels)}/{setting_info.FSUB_LIMIT})\n\n"
            + ("\n".join(lines) or "No channels added.") + "\n\nTap a channel to remove it.")
    rows = [[ui.btn(f"🗑 {c['title'][:30]}", f"set:fsubask:{c['id']}")] for c in channels]
    if len(channels) < setting_info.FSUB_LIMIT:
        rows.append([ui.btn("➕ Add channel", "set:fsubadd")])
    return text, ui.kb(*rows, footer())


CHANNELS = {
    "log_channel": ("📝 <b>Log channel</b>", "Only new user information is posted here."),
    "history_channel": ("📜 <b>History channel</b>", "Only user tracking is posted here."),
    "db_channel": ("🗃 <b>DB channel</b>", "Only new fixed links made by the owner are posted here."),
}


async def channel_view(key: str):
    title, about = CHANNELS[key]
    channel = (await setting_info.get())[key]
    current = (f"{ui.raw(channel['title'])} (<code>{channel['id']}</code>)"
               if channel else "Not set")
    rows = [[ui.btn("✏️ Change" if channel else "➕ Add", f"set:chadd:{key}")]]
    if channel:
        rows.append([ui.btn("🗑 Remove", f"set:chdel:{key}")])
    return f"{title}\n{about}\n\nCurrent: {current}", ui.kb(*rows, footer())


async def expiry_view():
    current = (await setting_info.get())["link_expiry"]
    def option(label, seconds):
        return ui.btn(("✅ " if current == seconds else "") + label, f"set:expset:{seconds}")
    return (f"⏱ <b>Link expiry</b>\n\nTemporary links expire after: {current // 60} min",
            ui.kb([option("1 min", 60), option("5 min", 300), option("10 min", 600)],
                  [option("30 min", 1800), option("1 hour", 3600)],
                  [ui.btn("✏️ Custom", "set:expcustom")], footer()))


async def admin_view():
    admins = (await setting_info.get())["admins"]
    lines, rows = [], []
    for user_id in admins[:20]:
        user = await user_info.get_user(user_id) or {}
        name = (user.get("first_name") or "Unknown")[:30]
        lines.append(f"• {ui.raw(name)} (<code>{user_id}</code>)")
        rows.append([ui.btn(f"🗑 {name}", f"set:admdel:{user_id}")])
    text = ("👮 <b>Admins</b>\nThey skip force sub and can use /addch, /del, /records.\n\n"
            + ("\n".join(lines) or "No admins yet."))
    return text, ui.kb(*rows, [ui.btn("➕ Add admin", "set:admadd")], footer())


async def prompt(query, state: FSMContext, target: State, text: str, back: str, **data):
    await state.set_state(target)
    await state.update_data(**data)
    await ui.edit(query, text, ui.kb(footer(back)))


@router.message(Command("setting"))
async def setting_command(message: Message, state: FSMContext):
    await state.clear()
    await ui.send_photo(message, *await home_view())


@router.callback_query(F.data.startswith("set:"))
async def buttons(query: CallbackQuery, state: FSMContext):
    parts = query.data.split(":")
    name, arg = parts[1], parts[2] if len(parts) > 2 else None
    await state.clear()  # any button abandons a pending input
    note = None
    view = None

    if name in ("home", "db", "status", "fsub", "exp", "adm"):
        view = {"home": home_view, "db": db_view, "status": status_view,
                "fsub": fsub_view, "exp": expiry_view, "adm": admin_view}[name]
    elif name == "fsubadd":
        await prompt(query, state, Input.fsub,
                     "Add me as admin to the channel, then send its ID, @username "
                     "or forward a post from it.", "set:fsub")
    elif name == "fsubask":
        await ui.edit(query, f"Remove force-sub channel <code>{int(arg)}</code>?",
                      ui.kb([ui.btn("✅ Confirm", f"set:fsubdel:{int(arg)}")], footer("set:fsub")))
    elif name == "fsubdel":
        await setting_info.remove_fsub(int(arg))
        view = fsub_view
    elif name in ("ch", "chadd", "chdel") and arg in CHANNELS:
        if name == "chadd":
            await prompt(query, state, getattr(Input, arg),
                         "Add me as admin with Post Messages, then send the channel ID, "
                         "@username or forward a post from it.", f"set:ch:{arg}")
        else:
            if name == "chdel":
                await setting_info.set_value(arg, None)
            await ui.edit(query, *await channel_view(arg))
    elif name == "expset" and arg and 60 <= int(arg) <= 86400:
        await setting_info.set_value("link_expiry", int(arg))
        view = expiry_view
    elif name == "expcustom":
        await prompt(query, state, Input.expiry,
                     "Send minutes from 1 to 1440, for example <code>15</code>.", "set:exp")
    elif name == "admadd":
        await prompt(query, state, Input.admin,
                     "Send the user ID. The user must have started the bot.", "set:adm")
    elif name == "admdel":
        await setting_info.remove_admin(int(arg))
        view = admin_view
    else:
        note = "Invalid button."

    if view:
        await ui.edit(query, *await view())
    await ui.alert(query, note)


async def retry(message: Message, text: str, back: str):
    await ui.send(message, f"❌ {text}\nSend it again or go back.", ui.kb(footer(back)))


async def done(message: Message, state: FSMContext, view):
    await state.clear()
    text, markup = view
    await ui.send_photo(message, "✅ Saved.\n\n" + text, markup)


@router.message(Input.fsub, ~F.text.startswith("/"))
async def add_fsub(message: Message, state: FSMContext, bot: Bot):
    chat, error = await resolve_channel(bot, message, "can_invite_users")
    if error:
        await retry(message, error, "set:fsub")
        return
    try:
        if chat.username:
            link = f"https://t.me/{chat.username}"
        else:
            link = (await bot.create_chat_invite_link(chat.id, name="force-sub")).invite_link
    except TelegramAPIError:
        await retry(message, "I could not create a join link for that channel.", "set:fsub")
        return
    result = await setting_info.add_fsub({"id": chat.id, "title": chat.title, "link": link})
    if result != "ok":
        await retry(message, "Already added." if result == "exists" else "Limit of 5 reached.",
                    "set:fsub")
        return
    await done(message, state, await fsub_view())


@router.message(Input.log_channel, ~F.text.startswith("/"))
@router.message(Input.history_channel, ~F.text.startswith("/"))
@router.message(Input.db_channel, ~F.text.startswith("/"))
async def add_report_channel(message: Message, state: FSMContext, bot: Bot):
    key = (await state.get_state()).split(":")[1]
    chat, error = await resolve_channel(bot, message, "can_post_messages")
    if error:
        await retry(message, error, f"set:ch:{key}")
        return
    await setting_info.set_value(key, {"id": chat.id, "title": chat.title})
    await done(message, state, await channel_view(key))


@router.message(Input.expiry, F.text, ~F.text.startswith("/"))
async def custom_expiry(message: Message, state: FSMContext):
    value = message.text.strip()
    if not re.fullmatch(r"[0-9]{1,4}", value) or not 1 <= int(value) <= 1440:
        await retry(message, "Send a number from 1 to 1440.", "set:exp")
        return
    await setting_info.set_value("link_expiry", int(value) * 60)
    await done(message, state, await expiry_view())


@router.message(Input.admin, F.text, ~F.text.startswith("/"))
async def add_admin(message: Message, state: FSMContext):
    value = message.text.strip()
    if not re.fullmatch(r"[0-9]{1,15}", value):
        await retry(message, "Send a numeric user ID.", "set:adm")
        return
    user_id = int(value)
    if user_id == config.owner_id or not await user_info.get_user(user_id):
        await retry(message, "That user has not started the bot, is banned, or is you.", "set:adm")
        return
    await setting_info.add_admin(user_id)
    await done(message, state, await admin_view())
