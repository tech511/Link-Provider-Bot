# handler/records.py
"""/records: users (5 per page) and the banned list."""
from math import ceil

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database import ban_user, user_info
from helper import ui
from helper.filters import IsStaff

router = Router(name="records")
router.message.filter(F.chat.type == "private", IsStaff())
router.callback_query.filter(IsStaff())
SIZE = 5


def profile(user: dict) -> str:
    name = " ".join(filter(None, (user.get("first_name"), user.get("last_name")))) or "—"
    username = f"@{user['username']}" if user.get("username") else "—"
    return (f"👤 <b>{ui.raw(name[:30])}</b>\nUsername: {username}\n"
            f"ID: <code>{user['user_id']}</code>")


async def users_view(page: int):
    total = await user_info.count_users()
    banned = await ban_user.count_banned()
    pages = max(1, ceil(total / SIZE))
    page = max(0, min(page, pages - 1))
    blocks = [f"{profile(u)}\nJoined: {u['joined_at']:%Y-%m-%d}"
              for u in await user_info.get_page(page, SIZE)]
    text = (f"📒 <b>Records</b> — page {page + 1}/{pages}\nUsers: {total} · Banned: {banned}\n\n"
            + ("\n\n".join(blocks) or "No users."))
    actions = ([ui.btn("🚫 Banned", "rec:ban:0")] if banned else []) + [ui.CLOSE]
    return text, ui.kb(ui.nav_row("rec:users", page, pages), actions)


async def banned_view(page: int):
    total = await ban_user.count_banned()
    if not total:
        return await users_view(0)
    pages = ceil(total / SIZE)
    page = max(0, min(page, pages - 1))
    blocks = [f"{profile(d['profile'])}\nReason: {ui.raw(d['reason'][:60])}\n"
              f"Banned: {d['banned_at']:%Y-%m-%d}" for d in await ban_user.get_page(page, SIZE)]
    text = f"🚫 <b>Banned users</b> — page {page + 1}/{pages}\n\n" + "\n\n".join(blocks)
    return text, ui.kb(ui.nav_row("rec:ban", page, pages),
                       [ui.btn("🔙 Back", "rec:users:0"), ui.CLOSE])


@router.message(Command("records"))
async def records(message: Message, state: FSMContext):
    await state.clear()
    await ui.send_photo(message, *await users_view(0))


@router.callback_query(F.data.startswith("rec:"))
async def turn_page(query: CallbackQuery):
    try:
        _, kind, page = query.data.split(":")
        view = {"users": users_view, "ban": banned_view}[kind]
        number = int(page)
    except (ValueError, KeyError):
        await ui.alert(query, "Invalid button.")
        return
    await ui.alert(query)
    await ui.edit(query, *await view(number))
