"""How the messages look."""

from datetime import datetime

import discord

from .storage import Commit

SAKURA_PINK = 0xFFB7C5


def commit_embed(commit: Commit) -> discord.Embed:
    """The embed for the dev channel, also used as the preview in the DM."""
    subject, _, body = commit.message.strip().partition("\n")
    body = body.strip()
    embed = discord.Embed(
        title=f"🌸 {_plain(subject, 120) or '(no message)'}",
        url=commit.url,
        description=_code_box(body, 2000) if body else None,
        color=SAKURA_PINK,
        timestamp=datetime.fromisoformat(commit.timestamp),
    )
    embed.set_author(
        name=commit.author,
        url=f"https://github.com/{commit.author}",
        icon_url=f"https://github.com/{commit.author}.png",
    )
    embed.add_field(name="Repository", value=_plain(commit.repo, 200))
    embed.add_field(name="Branch", value=_plain(commit.branch, 200))
    embed.add_field(name="Commit", value=f"[`{commit.sha[:7]}`]({commit.url})")
    return embed


def approval_text(commit: Commit) -> str:
    return f"**Share this commit in the dev channel?**\n{_code_box(commit.message, 1200)}"


def _code_box(message: str, limit: int) -> str:
    text = _shorten(message.strip() or "(no message)", limit)
    # Backticks in the message could close the box early, so an invisible
    # character keeps them apart. That adds at most half the length.
    text = text.replace("``", "`\u200b`")
    return f"```\n{text}\n```"


def _plain(text: str, limit: int) -> str:
    """Shorten text and stop Discord from formatting it."""
    # Escaping can at most double the length.
    return discord.utils.escape_markdown(_shorten(text, limit), ignore_links=False)


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"
