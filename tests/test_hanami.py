import hashlib
import hmac
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, Mock

import discord
from aiohttp.test_utils import TestClient, TestServer

from hanami.approvals import DecisionButton, approval_view
from hanami.bot import Hanami
from hanami.commands import clean
from hanami.config import Config, ConfigError
from hanami.embeds import approval_text, commit_embed
from hanami.github import commits_by, create_app
from hanami.storage import Commit, Storage

ENV = {
    "DISCORD_TOKEN": "token",
    "GITHUB_WEBHOOK_SECRET": "secret",
    "OWNER_ID": "1",
    "DEV_CHANNEL_ID": "2",
    "GITHUB_USERNAME": "Goose",
    "GITHUB_ORG": "Sakurahosting",
}


def make_commit(sha="a" * 40, message="Add petals\n\nPink ones"):
    return Commit(
        repo="Sakurahosting/Hanami",
        branch="main",
        sha=sha,
        message=message,
        url=f"https://github.com/Sakurahosting/Hanami/commit/{sha}",
        author="goose",
        timestamp="2026-12-24T12:00:00+01:00",
    )


def make_push(*authors, ref="refs/heads/main", repo="Sakurahosting/Hanami"):
    return {
        "ref": ref,
        "repository": {"full_name": repo},
        "commits": [
            {
                "id": f"{n:040x}",
                "message": "Add petals",
                "url": "https://github.com/x",
                "timestamp": "2026-12-24T12:00:00Z",
                "author": {"name": "G", **({"username": name} if name else {})},
            }
            for n, name in enumerate(authors)
        ],
    }


class ConfigTests(unittest.TestCase):
    def test_defaults(self):
        config = Config.from_env(ENV)
        self.assertEqual((config.host, config.port), ("127.0.0.1", 8080))

    def test_required_settings(self):
        for name in ENV:
            with self.subTest(name), self.assertRaisesRegex(ConfigError, name):
                Config.from_env({**ENV, name: " "})

    def test_ids_must_be_numbers(self):
        with self.assertRaisesRegex(ConfigError, "OWNER_ID"):
            Config.from_env({**ENV, "OWNER_ID": "goose"})


class StorageTests(unittest.TestCase):
    def test_survives_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder, "data", "hanami.db"))
            storage = Storage(path)
            self.assertTrue(storage.add(make_commit()))
            storage.close()

            storage = Storage(path)
            self.assertFalse(storage.add(make_commit()))
            self.assertEqual(storage.unsent(), [(1, make_commit())])
            storage.close()

    def test_only_one_decision(self):
        storage = Storage(":memory:")
        self.addCleanup(storage.close)
        storage.add(make_commit())
        self.assertTrue(storage.decide(1, "rejected"))
        self.assertFalse(storage.decide(1, "accepted"))


class EmbedTests(unittest.TestCase):
    def test_content(self):
        embed = commit_embed(make_commit())
        self.assertEqual(embed.title, "🌸 Add petals")
        self.assertEqual(embed.description, "```\nPink ones\n```")
        full_message = "```\nAdd petals\n\nPink ones\n```"
        self.assertTrue(approval_text(make_commit()).endswith(full_message))

    def test_one_line_message_has_no_code_box(self):
        embed = commit_embed(make_commit(message="Add petals"))
        self.assertEqual(embed.title, "🌸 Add petals")
        self.assertIsNone(embed.description)

    def test_message_cannot_break_out_of_the_code_box(self):
        for ticks in range(3, 9):
            fence = "`" * ticks
            commit = make_commit(message=f"Title\n\n{fence} @everyone {fence}")
            for text in (commit_embed(commit).description, approval_text(commit)):
                self.assertEqual(text.count("```"), 2)

    def test_discord_limits(self):
        for character in "*`":
            commit = make_commit(message=character * 5000 + "\n" + character * 5000)
            embed = commit_embed(commit)
            self.assertLessEqual(len(embed.title), 256)
            self.assertLessEqual(len(embed.description), 4096)
            self.assertLessEqual(len(embed), 6000)
            self.assertLessEqual(len(approval_text(commit)), 2000)

    def test_empty_message(self):
        self.assertIn("(no message)", commit_embed(make_commit(message="")).title)
        self.assertIn("(no message)", approval_text(make_commit(message="")))


class CommitFilterTests(unittest.TestCase):
    def shas(self, push):
        return [int(c.sha, 16) for c in commits_by("Goose", "Sakurahosting", push)]

    def test_only_own_commits(self):
        self.assertEqual(self.shas(make_push("goose", "duck", None, "Goose")), [0, 3])

    def test_tags_and_other_owners_are_ignored(self):
        self.assertEqual(self.shas(make_push("goose", ref="refs/tags/v1")), [])
        self.assertEqual(self.shas(make_push("goose", repo="Other/Hanami")), [])


class WebhookTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.on_push = Mock(return_value=1)
        self.client = TestClient(TestServer(create_app("secret", self.on_push)))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)

    async def post(self, body, secret="secret", **headers):
        digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        headers = {
            "Content-Type": "application/json",
            "X-GitHub-Event": "push",
            "X-Hub-Signature-256": f"sha256={digest}",
            **headers,
        }
        return (await self.client.post("/github", data=body, headers=headers)).status

    async def test_valid_push(self):
        self.assertEqual(await self.post(json.dumps(make_push("goose")).encode()), 200)
        self.on_push.assert_called_once_with(make_push("goose"))

    async def test_rejected_requests(self):
        with self.assertLogs("hanami.github", "WARNING"):
            self.assertEqual(await self.post(b"{}", secret="wrong"), 401)
        self.assertEqual((await self.client.post("/github", data=b"{}")).status, 401)
        self.assertEqual(await self.post(b"not json"), 400)
        self.assertEqual(await self.post(b"x", **{"Content-Type": "text/plain"}), 415)
        self.on_push.assert_not_called()

    async def test_other_events(self):
        self.assertEqual(await self.post(b"{}", **{"X-GitHub-Event": "ping"}), 200)
        self.on_push.assert_not_called()


class ApprovalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.storage = Storage(":memory:")
        self.addCleanup(self.storage.close)
        self.bot = Hanami(Config.from_env(ENV), self.storage)
        self.owner = Mock(send=AsyncMock())
        self.channel = MagicMock(spec=discord.TextChannel)
        self.channel.send = AsyncMock()
        self.bot.get_user = Mock(return_value=self.owner)
        self.bot.get_channel = Mock(return_value=self.channel)

    async def press(self, decision, user_id=1):
        interaction = Mock(client=self.bot, user=Mock(id=user_id))
        interaction.response = AsyncMock()
        interaction.followup = AsyncMock()
        interaction.edit_original_response = AsyncMock()
        await DecisionButton(decision, 1).callback(interaction)
        return interaction

    async def test_tells_the_panel_it_is_running(self):
        with self.assertLogs("hanami.bot", "INFO") as logs:
            await self.bot.on_ready()
        self.assertIn("Server marked as ready", logs.output[-1])

    async def test_one_dm_per_commit_and_never_twice(self):
        push = make_push("goose", "goose")
        self.assertEqual(self.bot.receive(push), 2)
        await self.bot.ask_owner()
        self.assertEqual(self.bot.receive({**push, "ref": "refs/heads/dev"}), 0)
        await self.bot.ask_owner()
        self.assertEqual(self.owner.send.await_count, 2)
        self.channel.send.assert_not_awaited()

    async def test_failed_dm_is_sent_later(self):
        self.storage.add(make_commit())
        self.owner.send.side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            await self.bot.ask_owner()
        self.owner.send.side_effect = None
        await self.bot.ask_owner()
        self.assertEqual(self.storage.unsent(), [])

    async def test_accept_posts_the_previewed_embed_once(self):
        self.storage.add(make_commit())
        await self.bot.ask_owner()
        interaction = await self.press("accepted")
        await self.press("accepted")
        self.channel.send.assert_awaited_once()
        self.assertEqual(
            self.channel.send.await_args.kwargs["embed"],
            self.owner.send.await_args.kwargs["embed"],
        )
        self.assertIsNone(interaction.edit_original_response.await_args.kwargs["view"])

    async def test_reject_never_posts(self):
        self.storage.add(make_commit())
        await self.press("rejected")
        await self.press("accepted")
        self.channel.send.assert_not_awaited()

    async def test_strangers_cannot_decide(self):
        self.storage.add(make_commit())
        await self.press("accepted", user_id=99)
        self.channel.send.assert_not_awaited()
        self.assertTrue(self.storage.decide(1, "accepted"))

    async def test_failed_post_can_be_retried(self):
        self.storage.add(make_commit())
        self.channel.send.side_effect = RuntimeError
        with self.assertLogs("hanami.approvals", "ERROR"):
            interaction = await self.press("accepted")
        interaction.edit_original_response.assert_not_awaited()
        self.channel.send.side_effect = None
        await self.press("accepted")
        self.assertEqual(self.channel.send.await_count, 2)

    async def test_buttons_can_be_restored_after_restart(self):
        template = DecisionButton.__discord_ui_compiled_template__
        for item, decision in zip(approval_view(7).children, ("accepted", "rejected")):
            match = template.fullmatch(item.custom_id)
            button = await DecisionButton.from_custom_id(Mock(), Mock(), match)
            self.assertEqual((button.decision, button.commit_id), (decision, 7))



class CleanTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.hanami = Mock(id=10)
        self.handled = self.message(self.hanami)
        self.waiting = self.message(self.hanami, components=["buttons"])
        self.from_owner = self.message(Mock(id=1))

    def message(self, author, components=()):
        return Mock(author=author, components=list(components), delete=AsyncMock())

    async def run_clean(self, user_id=1):
        async def history(limit):
            for message in (self.handled, self.waiting, self.from_owner):
                yield message

        client = Mock(config=Config.from_env(ENV), user=self.hanami)
        interaction = Mock(client=client, response=AsyncMock())
        interaction.user = Mock(id=user_id, create_dm=AsyncMock())
        interaction.user.create_dm.return_value = Mock(history=history)
        interaction.edit_original_response = AsyncMock()
        await clean.callback(interaction)
        return interaction

    async def test_deletes_only_handled_messages(self):
        interaction = await self.run_clean()
        self.handled.delete.assert_awaited_once()
        self.waiting.delete.assert_not_awaited()
        self.from_owner.delete.assert_not_awaited()
        content = interaction.edit_original_response.await_args.kwargs["content"]
        self.assertIn("Deleted 1 message.", content)

    async def test_strangers_cannot_clean(self):
        await self.run_clean(user_id=99)
        self.handled.delete.assert_not_awaited()

    def test_command_is_registered_for_dms_only(self):
        storage = Storage(":memory:")
        self.addCleanup(storage.close)
        bot = Hanami(Config.from_env(ENV), storage)
        payload = bot.tree.get_command("clean").to_dict(bot.tree)
        self.assertEqual(payload["contexts"], [1])


if __name__ == "__main__":
    unittest.main()
