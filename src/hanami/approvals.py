"""The Accept and Reject buttons in the owner's DMs."""

import logging
import re
from typing import TYPE_CHECKING, Any

import discord

from .embeds import commit_embed

if TYPE_CHECKING:
    from .bot import Hanami

log = logging.getLogger(__name__)


class DecisionButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=r"hanami:(?P<decision>accepted|rejected):(?P<id>[0-9]+)",
):
    """A button that carries its commit's ID, so it still works after a restart."""

    def __init__(self, decision: str, commit_id: int) -> None:
        accept = decision == "accepted"
        super().__init__(
            discord.ui.Button(
                label="Accept" if accept else "Reject",
                style=discord.ButtonStyle.success if accept else discord.ButtonStyle.danger,
                custom_id=f"hanami:{decision}:{commit_id}",
            )
        )
        self.decision = decision
        self.commit_id = commit_id

    @classmethod
    async def from_custom_id(
        cls, interaction: discord.Interaction, item: Any, match: re.Match[str]
    ) -> "DecisionButton":
        return cls(match["decision"], int(match["id"]))

    async def callback(self, interaction: "discord.Interaction[Hanami]") -> None:
        bot = interaction.client
        if interaction.user.id != bot.config.owner_id:
            await interaction.response.send_message(
                "Only Hanami's owner can decide this.", ephemeral=True
            )
            return

        await interaction.response.defer()
        commit = bot.storage.get(self.commit_id)
        # Deciding before posting stops a double click from posting twice.
        if commit is None or not bot.storage.decide(self.commit_id, self.decision):
            await interaction.followup.send("This commit was already handled.")
            return

        if self.decision == "accepted":
            try:
                await bot.post(commit)
            except Exception:
                log.exception("Could not post commit %s", commit.sha)
                bot.storage.reopen(self.commit_id)
                await interaction.followup.send(
                    "I couldn't post that in the dev channel. Check that I can see it, "
                    "send messages and embed links there, then press Accept again."
                )
                return
            result = "✅ **Accepted** and posted in the dev channel."
        else:
            result = "❌ **Rejected.** This commit won't be posted."
        await interaction.edit_original_response(
            content=result, embed=commit_embed(commit), view=None
        )


def approval_view(commit_id: int) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    view.add_item(DecisionButton("accepted", commit_id))
    view.add_item(DecisionButton("rejected", commit_id))
    return view
