# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from functools import wraps

from pyrogram import StopPropagation, enums, types

from anony import app, db


def _perm_check(*, allow_private: bool = False, allow_auth: bool = False):
    """Build a permission decorator for group admin or VC-manager handlers."""
    def decorator(func):
        @wraps(func)
        async def wrapper(_, update: types.Message | types.CallbackQuery, *args, **kwargs):
            chat = (
                update.chat
                if isinstance(update, types.Message)
                else update.message.chat
            )
            if allow_private and chat.type == enums.ChatType.PRIVATE:
                return await func(_, update, *args, **kwargs)

            user_id = update.from_user.id
            if (
                user_id in app.sudoers
                or (allow_auth and await db.is_auth(chat.id, user_id))
                or user_id in await db.get_admins(chat.id)
            ):
                return await func(_, update, *args, **kwargs)

            if isinstance(update, types.Message):
                return await update.reply_text(update.lang["user_no_perms"])
            return await update.answer(update.lang["user_no_perms"], show_alert=True)

        return wrapper

    return decorator


admin_check = _perm_check(allow_private=True)
can_manage_vc = _perm_check(allow_auth=True)


async def is_admin(chat_id: int, user_id: int) -> bool:
    if user_id in await db.get_admins(chat_id):
        return True
    try:
        member = await app.get_chat_member(chat_id, user_id)
        return member.status in [
            enums.ChatMemberStatus.ADMINISTRATOR,
            enums.ChatMemberStatus.OWNER,
        ]
    except Exception:
        raise StopPropagation


async def reload_admins(chat_id: int) -> list[int]:
    try:
        return [
            admin.user.id
            async for admin in app.get_chat_members(
                chat_id, filter=enums.ChatMembersFilter.ADMINISTRATORS
            )
            if not admin.user.is_bot
        ]
    except Exception:
        return []
