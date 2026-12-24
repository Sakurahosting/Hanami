"""Slash commands for the owner."""

from typing import TYPE_CHECKING

import discord
from discord import app_commands

if TYPE_CHECKING:
    from .bot import Hanami


@app_commands.command(description="Delete Hanami's messages about commits you already handled")
@app_commands.allowed_contexts(guilds=False, dms=True, private_channels=False)
async def clean(interaction: "discord.Interaction[Hanami]") -> None:
    bot = interaction.client
    if interaction.user.id != bot.config.owner_id:
        await interaction.response.send_message(
            "Only Hanami's owner can use this.", ephemeral=True
        )
        return

    await interaction.response.defer(ephemeral=True, thinking=True)
    dm = await interaction.user.create_dm()
    deleted = 0
    async for message in dm.history(limit=None):
        # Discord only lets bots delete their own messages in a DM. A message that
        # still has buttons is a commit waiting for a decision.
        if message.author.id == bot.user.id and not message.components:
            try:
                await message.delete()
            except discord.NotFound:
                continue
            deleted += 1
    noun = "message" if deleted == 1 else "messages"
    await interaction.edit_original_response(
        content=f"🧹 Deleted {deleted} {noun}. Commits waiting for your answer are still here."
    )
