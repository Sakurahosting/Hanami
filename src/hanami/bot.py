"""The Discord connection, which ties everything together."""

import asyncio
import logging
from typing import Any

import discord
from aiohttp import web
from discord import app_commands

from .approvals import DecisionButton, approval_view
from .commands import clean
from .config import Config
from .embeds import approval_text, commit_embed
from .github import commits_by, create_app
from .storage import Commit, Storage

log = logging.getLogger(__name__)

# How long to wait before trying again when a DM could not be sent.
RETRY_SECONDS = 300


class Hanami(discord.Client):
    def __init__(self, config: Config, storage: Storage) -> None:
        super().__init__(
            intents=discord.Intents(guilds=True),
            allowed_mentions=discord.AllowedMentions.none(),
        )
        self.config = config
        self.storage = storage
        self.tree = app_commands.CommandTree(self)
        self.tree.add_command(clean)
        self._new_commits = asyncio.Event()
        self._dm_task: asyncio.Task[None] | None = None
        self._runner: web.AppRunner | None = None

    async def setup_hook(self) -> None:
        self.add_dynamic_items(DecisionButton)
        app = create_app(self.config.webhook_secret, self.receive)
        self._runner = web.AppRunner(app)
        await self._runner.setup()
        await web.TCPSite(self._runner, self.config.host, self.config.port).start()
        log.info("Listening for GitHub on %s:%s", self.config.host, self.config.port)
        self._dm_task = asyncio.create_task(self._send_dms())
        try:
            await self.tree.sync()
        except discord.HTTPException:
            # Sharing commits works without the commands.
            log.exception("Could not register the slash commands")

    async def on_ready(self) -> None:
        log.info("Logged in as %s", self.user)
        # The Pterodactyl egg waits for this exact text to show the bot as running.
        log.info("Server marked as ready")

    async def close(self) -> None:
        if self._dm_task:
            self._dm_task.cancel()
        if self._runner:
            await self._runner.cleanup()
        await super().close()

    def receive(self, push: dict[str, Any]) -> int:
        """Save the owner's new commits from a push. The DMs follow separately,
        so GitHub gets its answer right away."""
        commits = commits_by(self.config.github_username, self.config.github_org, push)
        added = sum(self.storage.add(commit) for commit in commits)
        if added:
            self._new_commits.set()
        return added

    async def ask_owner(self) -> None:
        """DM the owner about every commit they haven't been asked about."""
        for commit_id, commit in self.storage.unsent():
            owner = self.get_user(self.config.owner_id) or await self.fetch_user(
                self.config.owner_id
            )
            await owner.send(
                approval_text(commit),
                embed=commit_embed(commit),
                view=approval_view(commit_id),
            )
            self.storage.mark_sent(commit_id)

    async def post(self, commit: Commit) -> None:
        """Post an accepted commit in the dev channel."""
        channel_id = self.config.dev_channel_id
        channel = self.get_channel(channel_id) or await self.fetch_channel(channel_id)
        if not isinstance(channel, discord.abc.Messageable):
            raise TypeError(f"Channel {channel_id} cannot receive messages")
        await channel.send(embed=commit_embed(commit))

    async def _send_dms(self) -> None:
        while True:
            self._new_commits.clear()
            try:
                await self.ask_owner()
            except Exception:
                log.exception("Could not DM the owner, will try again")
            try:
                await asyncio.wait_for(self._new_commits.wait(), RETRY_SECONDS)
            except TimeoutError:
                pass
