"""Sender accounts for stickers that come from outside the app: other systems (hooks) and mail.

A sender is a User row with is_bot=True: it can author stickers (so the board, notifications and
history work unchanged) but it never signs in and is hidden from people lists."""

import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from .models import User


async def new_bot(db: AsyncSession, name: str) -> User:
    bot = User(
        login=f"bot.{secrets.token_hex(6)}", first_name=name[:60], last_name="", display_name=name[:120],
        password_hash="!",  # not an argon2 hash: no password ever matches
        is_active=False, is_bot=True,
    )
    db.add(bot)
    await db.flush()
    return bot


def rename_bot(bot: User, name: str) -> None:
    bot.first_name = name[:60]
    bot.display_name = name[:120]
