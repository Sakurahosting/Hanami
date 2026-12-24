"""Receives pushes from GitHub."""

import hashlib
import hmac
import json
import logging
from collections.abc import Callable
from typing import Any

from aiohttp import web

from .storage import Commit

log = logging.getLogger(__name__)

# GitHub caps webhook payloads at 25 MB.
MAX_PAYLOAD = 25 * 1024 * 1024
BRANCH_PREFIX = "refs/heads/"


def commits_by(username: str, org: str, push: dict[str, Any]) -> list[Commit]:
    """The commits in a push that belong to the user and the organization."""
    repo = push["repository"]["full_name"]
    ref = push["ref"]
    if repo.partition("/")[0].lower() != org.lower() or not ref.startswith(BRANCH_PREFIX):
        return []

    commits = []
    for commit in push["commits"]:
        # GitHub leaves the username out if the commit's email address
        # doesn't belong to a GitHub account.
        author = commit["author"].get("username") or ""
        if author.lower() != username.lower():
            log.info(
                "Skipped %s in %s: its GitHub author is %s",
                commit["id"][:7],
                repo,
                author or "unknown",
            )
            continue
        commits.append(
            Commit(
                repo=repo,
                branch=ref.removeprefix(BRANCH_PREFIX),
                sha=commit["id"],
                message=commit["message"],
                url=commit["url"],
                author=author,
                timestamp=commit["timestamp"],
            )
        )
    return commits


def valid_signature(secret: str, body: bytes, header: str) -> bool:
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), header.encode(errors="replace"))


def create_app(secret: str, on_push: Callable[[dict[str, Any]], int]) -> web.Application:
    """The web app. on_push handles a push and returns how many commits are new."""

    async def github(request: web.Request) -> web.Response:
        signature = request.headers.get("X-Hub-Signature-256")
        if not signature:
            return web.Response(status=401, text="missing signature")
        body = await request.read()
        if not valid_signature(secret, body, signature):
            log.warning("Rejected a webhook with a bad signature")
            return web.Response(status=401, text="bad signature")

        event = request.headers.get("X-GitHub-Event", "")
        if event != "push":
            return web.Response(text=f"ignored: {event} event")
        if request.content_type != "application/json":
            return web.Response(
                status=415, text="set the webhook's content type to application/json"
            )
        try:
            push = json.loads(body)
        except ValueError:
            return web.Response(status=400, text="invalid JSON")
        return web.Response(text=f"new commits: {on_push(push)}")

    async def health(_: web.Request) -> web.Response:
        return web.Response(text="ok")

    app = web.Application(client_max_size=MAX_PAYLOAD)
    app.router.add_post("/github", github)
    app.router.add_get("/health", health)
    return app
